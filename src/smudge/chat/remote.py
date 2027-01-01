"""The tutor for the app on the web. `smudge tutor CODE --for SITE` runs here, on the student's computer, beside the Claude Code or Codex they already signed in to.

The page keeps the record. It asks this for replies, and when the tutor wants a tool, this asks the page to run it. So nothing of the record is stored here but the chats.
Only the one site may call, and only with the code it made. The page's half is web/src/chat/link.ts and tools/browser/bridge.py.
"""
from __future__ import annotations

import hmac
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import parse_qsl, urlsplit
from urllib.request import urlopen

from smudge import brand
from smudge.api import chat as chat_routes
from smudge.api.http import ApiError, App, Request, Routes, sse
from smudge.server import Server, make_handler
from smudge.store import Store, default_data_dir

from .adapter import SmudgeHost
from .engine import Chat
from .providers.agy import Antigravity
from .providers.claude import ClaudeCode
from .providers.codex import Codex
from .store import new_id
from .toolserver import ToolServer

PORTS = (8764, 8774, 8784)                          # the page tries these, in this order
WAIT = 120                                          # seconds for the page to run a tool: making a question takes a while
routes = Routes()


class Page:
    """The open page. It listens for work and posts back what came of it. With two tabs open, the one opened last does the work."""

    def __init__(self) -> None:
        self.tabs: list[queue.Queue] = []
        self.waiting: dict[str, tuple[threading.Event, list[Any]]] = {}

    def ask(self, record: str, method: str, *args: Any) -> Any:
        if not self.tabs:
            raise ApiError(409, f"{brand.NAME} is not open in your browser.", "Open it, then ask again.")
        cid, done, out = new_id("w"), threading.Event(), []
        self.waiting[cid] = (done, out)
        self.tabs[-1].put({"id": cid, "record": record, "method": method, "args": args})
        try:
            if not done.wait(WAIT):
                raise ApiError(504, f"{brand.NAME} did not answer in your browser.", "Look at its page, then try again.")
        finally:
            self.waiting.pop(cid, None)
        b = out[0]
        if e := b.get("error"):
            raise ApiError(int(e.get("status") or 500), str(e.get("message") or "That did not work."), e.get("fix"), e.get("code"))
        return b.get("value")

    def work(self) -> Iterator[tuple[None, Any]]:
        mine: queue.Queue = queue.Queue()
        self.tabs.append(mine)
        try:
            yield None, {"ready": True}
            while True:
                try:
                    yield None, mine.get(timeout=10)
                except queue.Empty:
                    yield None, None
        finally:
            self.tabs.remove(mine)


class PageHost(SmudgeHost):
    """The app, when its record is in a page: everything about the record is asked there."""

    def __init__(self, store: Store, page: Page, record: str):
        super().__init__(store)
        self.ask = lambda method, *a: page.ask(record, method, *a)

    def locked(self) -> str | None:
        return self.ask("locked")

    def system(self) -> str:
        return self.ask("system")

    def tools(self) -> list[dict[str, Any]]:
        return [t for t in super().tools() if t["name"] != "change"]        # the page on the web cannot be changed by talking to it

    def call(self, name: str, args: dict[str, Any], thread: dict[str, Any]) -> tuple[str, bool]:
        text, failed = self.ask("call", name, args, {k: thread.get(k) for k in ("id", "last_screen", "about_json")})
        return text, failed

    def label(self, name: str, args: dict[str, Any] | None) -> str:
        return self.ask("label", name, args) if name == "read" and args else super().label(name, args)

    def question(self, question_id: str) -> dict[str, Any] | str | None:
        return self.ask("question", question_id)

    def answer(self, question_id: str, picked: Any) -> dict[str, Any]:
        return self.ask("answer", question_id, picked)

    def default(self) -> dict[str, str | None]:
        return self.ask("default")


@routes.get("/api/page/hello")
def hello(req: Request) -> Any:
    return {"app": brand.SLUG}


@routes.get("/api/page/work")
def work(req: Request) -> Any:
    return sse(req.app.extra["page"].work())


@routes.post("/api/page/done")
def done(req: Request) -> Any:
    b = req.json()
    if w := req.app.extra["page"].waiting.get(str(b.get("id"))):
        w[1].append(b)
        w[0].set()
    return {}


def folder() -> Path:
    f = default_data_dir() / "web-tutor"
    f.mkdir(parents=True, exist_ok=True)
    return f


def pairs() -> list[list[str]]:
    """[site, code], newest last."""
    try:
        return json.loads((folder() / "sites.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def pair(site: str, code: str) -> None:
    f = folder() / "sites.json"
    f.write_text(json.dumps([p for p in pairs() if p != [site, code]][-9:] + [[site, code]]), encoding="utf-8")
    if os.name != "nt":
        f.chmod(0o600)


def make(port: int) -> Server:
    page, stores = Page(), {}
    for record in ("own", "sample"):
        d = folder() / record
        d.mkdir(exist_ok=True)
        stores[record] = Store(d)
    app = App(stores["own"], {}, extra={"sample": stores["sample"], "page": page, "chat": {}})
    tools = ToolServer()
    for record, store in stores.items():
        host = PageHost(store, page, record)
        cwd = host.folder / "empty"
        cwd.mkdir(exist_ok=True)
        app.extra["chat"][str(store.db_path)] = Chat(host, [ClaudeCode(cwd, tools), Codex(cwd, brand.SLUG), Antigravity(cwd, tools)])
    base = make_handler(app, routes=[*routes.all, *chat_routes.routes.all])

    class Handler(base):                                                    # type: ignore[misc, valid-type]
        site: str | None = None

        def trusted(self, api: bool, extension: bool = False) -> bool:
            """This computer's own name, a site it was started for, and that site's code."""
            port = self.server.server_address[1]
            origin = (self.headers.get("Origin") or "").strip()
            if (self.headers.get("Host") or "").strip() not in (f"127.0.0.1:{port}", f"localhost:{port}") or not any(s == origin for s, _ in pairs()):
                return False
            self.site = origin
            code = self.headers.get("X-Tutor-Code") or dict(parse_qsl(urlsplit(self.path).query)).get("code") or ""      # a stream cannot carry a header
            return any(s == origin and hmac.compare_digest(c.encode(), code.encode()) for s, c in pairs())

        def page(self, path: str) -> None:
            self.fail(ApiError(404, "Nothing here."))

        def do_OPTIONS(self) -> None:
            self.site = o if any(s == (o := (self.headers.get("Origin") or "").strip()) for s, _ in pairs()) else None
            self.send_response(204 if self.site else 403)
            for k, v in (("Methods", "GET, POST, PATCH"), ("Headers", "Content-Type, X-Record, X-Tutor-Code, X-Filename"), ("Private-Network", "true"), ("Local-Network", "true")):
                self.send_header(f"Access-Control-Allow-{k}", v)
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def end_headers(self) -> None:
            if self.site:
                self.send_header("Access-Control-Allow-Origin", self.site)
                self.send_header("Vary", "Origin")
            self.site = None                                                # the next request on this connection is asked again
            super().end_headers()

    return Server(("127.0.0.1", port), Handler)


def _up(port: int) -> bool:
    """Is it ours there? It says no without a code, but says it in our words."""
    try:
        urlopen(f"http://127.0.0.1:{port}/api/page/hello", timeout=2)
    except OSError as e:
        return getattr(e, "code", 0) == 403 and b"only be opened on this computer" in e.read()           # type: ignore[attr-defined]
    return False


def stay() -> int:
    for port in PORTS:
        try:
            srv = make(port)
        except OSError:
            continue
        srv.serve_forever()
    return 1


def run(site: str | None, code: str | None) -> int:
    """Pair, start it in the background if it is not running, and say what the student should do next."""
    if site and code:
        pair(site, code)
    elif not pairs():
        print(f"Open {brand.NAME} on the web, press Tutor, and copy the line it gives you.")
        return 1
    if not any(_up(p) for p in PORTS):
        log = open(folder() / "log.txt", "w", encoding="utf-8")
        quiet: dict[str, Any] = {"creationflags": 0x00000008 | 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}      # on Windows: no window, and not closed with this one
        subprocess.Popen([sys.executable, "-m", brand.SLUG, "tutor", "--stay"], stdin=subprocess.DEVNULL, stdout=log, stderr=log, close_fds=True, **quiet)
        for _ in range(60):
            time.sleep(.5)
            if any(_up(p) for p in PORTS):
                break
        else:
            print(f"It did not start. The reason is in {folder() / 'log.txt'}", file=sys.stderr)
            return 1
    ready = [p for p in (ClaudeCode(folder(), ToolServer()), Codex(folder(), brand.SLUG), Antigravity(folder(), ToolServer()))]
    said = [p.status() for p in ready]
    on = [s["name"] for s in said if s["installed"] and s["signed_in"]]
    print(f"The tutor is running on this computer, until it restarts. `{brand.SLUG} tutor` starts it again.")
    print(f"It can use: {', '.join(on)}. Go back to {brand.NAME} in your browser." if on else
          "No AI is signed in yet. Sign in to one of these, then go back to the page:\n" + "\n".join(f"- {s['name']}: {s.get('fix') or 'not installed'}" for s in said))
    return 0 if on else 2
