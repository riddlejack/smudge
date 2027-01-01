"""The local web server. Binds 127.0.0.1 only and turns away other hosts and origins (DNS rebinding, cross-site requests).

Routes live in api/. Anything else is the built page in web/, with index.html for app addresses such as /practice.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit
from urllib.request import urlopen

from smudge import brand, db, jobs, mine
from smudge.connect import bundle
from smudge.api import all_routes
from smudge.api.http import MAX_JSON, MAX_UPLOAD, ApiError, App, Reply, Request
from smudge.contract import ContractError
from smudge.store import Store, load_or_create_secrets

WEB_DIR = Path(os.environ.get(f"{brand.SLUG.upper()}_WEB") or Path(__file__).resolve().parent / "web")
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; connect-src 'self'; "
       "frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")                                  # Windows reads these from its registry, where other programs change them
mimetypes.add_type("font/woff2", ".woff2")


def make_handler(app: App, also: str | None = None, routes: list[Any] | None = None) -> type[BaseHTTPRequestHandler]:
    routes = all_routes() if routes is None else routes

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def trusted(self, api: bool, extension: bool = False) -> bool:
            """Host stops DNS rebinding. Origin and Sec-Fetch-Site stop other sites, and other apps on this computer's ports."""
            port = self.server.server_address[1]
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origins = {f"http://{h}" for h in hosts}
            if also:                            # one more address the student named when starting it, such as their own private link to a phone
                hosts.add(urlsplit(also).netloc)
                origins.add(also)
            if (self.headers.get("Host") or "").strip() not in hosts:
                return False
            if not api:
                return True                     # a link from anywhere may open the page itself
            origin = self.headers.get("Origin")
            if extension and re.fullmatch(r"(chrome|moz)-extension://[\w-]+", (origin or "").strip()):
                return True                     # our browser extension, on its own two addresses. Those ask for a key as well
            site = self.headers.get("Sec-Fetch-Site")
            if site == "none" and self.headers.get("Sec-Fetch-Mode") != "navigate" and not extension:
                return False                    # "none" is an address someone typed, or a browser extension reading in the background, which sends no Origin
            return (origin is None or origin.strip() in origins) and site in (None, "same-origin", "none")

        def reply(self, r: Reply) -> None:
            self.send_response(r.status)
            body = r.body.read_bytes() if isinstance(r.body, Path) else r.body
            self.send_header("Content-Type", r.type)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in ({"Cache-Control": "no-store"} | r.headers).items():
                self.send_header(k, v)
            if isinstance(body, (bytes, bytearray)):
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
                return
            self.close_connection = True
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                for chunk in body:
                    self.wfile.write(chunk)
                    self.wfile.flush()
            finally:
                if hasattr(body, "close"):
                    body.close()                # lets the generator clean up when the page goes away

        def json(self, value: Any, status: int = 200) -> None:
            self.reply(Reply(json.dumps(value, ensure_ascii=False).encode(), status, "application/json; charset=utf-8"))

        def fail(self, e: ApiError) -> None:
            self.json(e.body(), e.status)

        def handle_any(self) -> None:
            url = urlsplit(self.path)
            path = url.path
            api = path.startswith(("/api/", "/mcp/"))
            if not self.trusted(api, path.startswith("/api/ext/")):
                self.close_connection = True
                return self.fail(ApiError(403, "This page may only be opened on this computer.", code="forbidden"))
            if not api:
                return self.page(path)
            found = [(r, m) for r in routes if (m := r.regex.match(path))]
            route, match = next(((r, m) for r, m in found if r.method == self.command), (None, None))
            size = self.headers.get("Content-Length") or "0"
            limit = MAX_UPLOAD if route and route.upload else MAX_JSON
            if not route or not size.isdigit() or int(size) > limit or self.headers.get("Transfer-Encoding"):
                self.close_connection = True    # the body is not read
                return self.fail(ApiError(405, "Not allowed here.") if found and not route else ApiError(404, "Nothing here.") if not route
                                 else ApiError(413, "That file is too large."))
            req = Request(app, self.command, path, {k: unquote(v) for k, v in match.groupdict().items()}, dict(parse_qsl(url.query)), self.headers,
                          self.rfile.read(int(size)))
            if route.handler is None:
                return self.fail(ApiError(501, "This part is not built yet.", code="todo"))
            out = route.handler(req)
            self.reply(out) if isinstance(out, Reply) else self.json(out)

        def page(self, path: str) -> None:
            if path in ("/mine.css", "/mine.js"):                    # the student's own changes: mine.py
                text = mine.css(app.store) if path.endswith(".css") else mine.js(app.store, dict(parse_qsl(urlsplit(self.path).query)).get("of", ""))
                return self.reply(Reply(text.encode(), type=f"text/{'css' if path.endswith('.css') else 'javascript'}; charset=utf-8", headers={"Cache-Control": "no-store", "Content-Security-Policy": CSP}))
            root = WEB_DIR.resolve()
            f = (root / unquote(path).lstrip("/")).resolve()
            if root not in f.parents or not f.is_file():
                if re.search(r"\.\w+$", path) and not path.startswith(("/practice/", "/study/")):      # a topic's address has a dot in it: /practice/lr.weaken
                    return self.fail(ApiError(404, "Nothing here."))
                f = root / "index.html"
            if not f.is_file():
                return self.fail(ApiError(503, "The page has not been built.", "Run: cd web && npm ci && npm run build"))
            kind = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            if kind.startswith("text/"):
                kind += "; charset=utf-8"
            cache = "public, max-age=31536000, immutable" if "/assets/" in path else "no-cache"
            self.reply(Reply(f, type=kind, headers={"Cache-Control": cache, "Content-Security-Policy": CSP}))

        def run(self) -> None:
            try:
                self.handle_any()
            except ApiError as e:
                self.fail(e)
            except ContractError as e:
                self.fail(ApiError(400, str(e)))
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):         # the last is what Windows says
                self.close_connection = True    # the page went away
            except Exception:
                traceback.print_exc()
                self.close_connection = True
                try:
                    self.fail(ApiError(500, "Something went wrong here.", "Try again. The details are in the terminal.", code="crash"))
                except OSError:
                    pass

        do_GET = do_HEAD = do_POST = do_PATCH = do_DELETE = run

        def log_message(self, *a: Any) -> None:
            pass

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"                               # on Windows it means two programs may take the same port

    def handle_error(self, request: Any, client_address: Any) -> None:
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            super().handle_error(request, client_address)

    def server_bind(self) -> None:
        """Python's own looks up this computer's network name first, which can take half a minute where the network is slow to answer. Nothing here uses it."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def create_server(store: Store, port: int = 8765, allow_demo_switch: bool = False, also: str | None = None) -> tuple[ThreadingHTTPServer, dict[str, str]]:
    """Ready but not serving. Port 0 picks a free one."""
    secrets = load_or_create_secrets(store.data_dir)
    store.load_packs()
    bundle.refresh(store)                                               # the copy other apps start: never older than this one
    jobs.fail_stale(store)
    app = App(store, secrets, sample=allow_demo_switch or bool((store.get_profile() or {}).get("is_sample")))
    srv = Server(("127.0.0.1", port), make_handler(app, also))
    app.port = srv.server_address[1]
    srv.app = app                                                       # type: ignore[attr-defined]
    return srv, secrets


def warm(store: Store) -> None:
    """Read a long record once in the background, so the first page does not wait for it."""
    from smudge import plan, sets
    try:
        with sets.opened(store) as rec:
            plan.today(rec)
            used = bool(rec.rows)
        if used:
            db.back_up(store.db_path)
    except Exception:                                                   # no profile yet, or trouble the page will report itself
        pass


class Running:
    """One running copy a records folder. Two would number the same chat's events and cut off each other's replies."""

    def __init__(self, folder: Path):
        self.note, self.file = folder / "running.json", open(folder / "running.lock", "a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.ours = True
        except OSError:
            self.ours = False

    def url(self) -> str | None:
        """Where the copy that holds the folder is, once it has said."""
        for _ in range(20):
            try:
                url = json.loads(self.note.read_text(encoding="utf-8"))["url"]
                with urlopen(url + "api/health", timeout=2) as r:
                    return url if r.status == 200 else None
            except (OSError, ValueError, KeyError):
                time.sleep(.25)
        return None

    def close(self) -> None:
        if self.ours:
            self.note.unlink(missing_ok=True)
        self.file.close()                                               # the lock goes with it, also when the app is killed


TEXT_BROWSERS = {"www-browser", "links", "elinks", "lynx", "w3m"}


def show(url: str) -> None:
    """Open the page. Not in a text browser, the only kind over SSH: it would take over this terminal and could not draw the page."""
    try:
        if Path(getattr(webbrowser.get(), "name", "")).name not in TEXT_BROWSERS:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()      # some do not return until they are closed
    except webbrowser.Error:
        pass                                                            # none here. The address is printed


def run_server(store: Store, port: int = 8765, open_browser: bool = True, allow_demo_switch: bool = False, also: str | None = None) -> int:
    running = Running(store.data_dir)
    if not running.ours:
        url = running.url()
        running.close()
        print(f"{brand.NAME} is already running at {url}" if url else f"{brand.NAME} is already running on these records, but it does not answer. Close it, then start it again.", flush=True)
        if url and open_browser:
            webbrowser.open(url)
        return 0 if url else 1
    try:
        srv, _ = create_server(store, port, allow_demo_switch, also)
    except OSError:
        srv, _ = create_server(store, 0, allow_demo_switch, also)             # taken: use a free port and say which
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    running.note.write_text(json.dumps({"url": url}))
    print(f"{brand.NAME} is running at {url}\nYour records are in {store.data_dir}\n"
          f"Leave this window open while you study. Ctrl+C or closing it stops the app; `{brand.SLUG}` starts it again.", flush=True)
    threading.Thread(target=warm, args=(store,), daemon=True).start()
    if open_browser:
        show(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        srv.server_close()
        running.close()
    return 0
