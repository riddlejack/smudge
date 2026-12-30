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


def call(method, url, body, headers):
    u, sent = urlsplit(url), Message()                  # looks a header up whatever its capitals, as the server does
    for k, v in json.loads(headers):
        sent[k] = v
    r, m = next(((r, m) for r in routes if r.method == method and (m := r.regex.match(u.path))), (None, None))
    try:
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
