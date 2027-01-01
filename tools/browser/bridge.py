"""Runs inside the page: hands each request to the same routes the server uses."""
import io
import json
import shutil
import sqlite3
import sys
import traceback
import types
import zipfile
from email.message import Message
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

sys.path.insert(0, "/app")
from smudge import brand, jobs  # noqa: E402
from smudge.api.http import ApiError, App, Reply, Request  # noqa: E402
from smudge.server import all_routes  # noqa: E402
from smudge.store import Store  # noqa: E402

class Now:
    """A page has no threads, so a job runs to its end before the answer goes back."""

    def __init__(self, target, **_):
        self.start = target


jobs.threading = types.SimpleNamespace(**{**vars(jobs.threading), "Thread": Now})
DB = brand.records(Path("/data"))
EXAMS = {p.name.split(".")[0] for p in Path("/app/smudge/data/exams").iterdir() if p.name[0] not in "._"}
store = Store(DB.parent)
store.load_packs()
app, routes = App(store, {}), all_routes()


def tutor(method, path, body, record):
    """What the page's own tutor needs: the words it starts with, its tools, and a way to run one. The AI itself is called by the page (web/src/chat/page.ts), with the student's key, never through here."""
    from smudge.chat import figures
    from smudge.chat.adapter import SmudgeHost
    host = SmudgeHost(app.store if record == "sample" else app.extra.get("own") or app.store)
    if method == "GET":
        return {"system": host.system(), "tools": [t for t in host.tools() if t["name"] != "change"], "locked": host.locked()}
    b = json.loads(body.to_bytes())
    if "method" in b:                                   # the tutor runs on the student's computer and asks about the record here: src/smudge/chat/remote.py
        if b["method"] not in ("locked", "system", "call", "label", "question", "answer", "default"):
            raise ApiError(404, "Not here.")
        try:
            return {"value": getattr(host, b["method"])(*b.get("args", []))}
        except ApiError as e:
            return {"error": e.body()["error"] | {"status": e.status}}
    name, args, thread = b["name"], b.get("args") or {}, {"id": b["thread"], "last_screen": b.get("screen"), "about_json": None}
    try:
        if name == "show":
            spec = args.get("spec")
            if isinstance(spec, dict) and set(spec) == {"kind"} and spec["kind"] in figures.SHAPES:
                return {"text": f"{spec['kind']}: {figures.SHAPES[spec['kind']]}"}
            wrong = figures.check(spec)
            return {"text": wrong, "failed": True} if wrong else {"text": "Shown.", "show": spec}
        text, failed = host.call(name, args, thread)
        return {"text": text, "failed": failed}
    except ApiError as e:
        return {"text": e.body()["error"]["message"], "failed": True}
    except (TypeError, KeyError, ValueError) as e:
        return {"text": f"That did not work: {e}", "failed": True}


def call(method, url, body, headers):
    u, sent = urlsplit(url), Message()                  # looks a header up whatever its capitals, as the server does
    for k, v in json.loads(headers):
        sent[k] = v
    r, m = next(((r, m) for r in routes if r.method == method and (m := r.regex.match(u.path))), (None, None))
    try:
        if u.path == "/api/page/tutor":
            return 200, "application/json", json.dumps(tutor(method, u.path, body, sent.get("X-Record")), ensure_ascii=False, default=str).encode()
        if not r or u.path.startswith("/api/chat"):
            raise ApiError(404, "Not here.")
        out = r.handler(Request(app, method, u.path, {k: unquote(v) for k, v in m.groupdict().items()}, dict(parse_qsl(u.query)), sent, body.to_bytes()))
        if isinstance(out, Reply):
            return out.status, out.type, out.body.read_bytes() if isinstance(out.body, Path) else bytes(out.body)
        status, out = 200, out
    except ApiError as e:
        status, out = e.status, e.body()
    except Exception:
        traceback.print_exc()
        status, out = 500, ApiError(500, "Something went wrong here.", "Try again.", code="crash").body()
    return status, "application/json", json.dumps(out, ensure_ascii=False).encode()


def load(data):
    """A saved copy back in place of the record here. Says what is wrong with it, or nothing."""
    new = DB.with_suffix(".new")
    try:
        raw = data.to_bytes()
        if zipfile.is_zipfile(io.BytesIO(raw)):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                raw = z.read(next(n for n in z.namelist() if n.endswith(".db")))
        new.write_bytes(raw)
        con = sqlite3.connect(new)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        con.execute("SELECT count(*) FROM answers").fetchone()
        con.close()
        if not ok:
            raise ValueError
        other = Store(new.parent, new.name)
        other.load_packs()        # an older copy is brought up to date before it replaces anything
        its = (other.get_profile() or {}).get("exam_id")
        if its and its not in EXAMS:                    # every page would ask for questions this build does not have
            new.unlink(missing_ok=True)
            return f"That copy is for the {its.upper()}, and this page only has the {' and '.join(sorted(EXAMS)).upper()}. Nothing was changed."
    except Exception:
        new.unlink(missing_ok=True)
        return "That file is not a copy saved from here. Nothing was changed."
    for x in ("-wal", "-shm"):
        DB.with_name(DB.name + x).unlink(missing_ok=True)
    shutil.move(new, DB)
    return None
