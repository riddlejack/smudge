"""Work that takes longer than a request: fetching a test, making questions, reading a chat export. The page polls /api/jobs/<id>."""
from __future__ import annotations

import json
import secrets
import threading
import traceback
from typing import Any, Callable

from smudge.db import now_iso


class JobError(Exception):
    """Fails the job with words for the student. `fix` says what to do next."""

    def __init__(self, message: str, fix: str | None = None):
        super().__init__(message)
        self.message, self.fix = message, fix


class Job:
    def __init__(self, store: Any, id: str):
        self.store, self.id = store, id

    def step(self, done: int | None = None, total: int | None = None, note: str | None = None) -> None:
        self._set(done=done, total=total, note=note)

    def _set(self, **cols: Any) -> None:
        cols = {k: v for k, v in cols.items() if v is not None} | {"updated_at": now_iso()}
        with self.store.connect() as con:
            con.execute(f"UPDATE jobs SET {', '.join(f'{k} = ?' for k in cols)} WHERE id = ?", (*cols.values(), self.id))


def start(store: Any, kind: str, work: Callable[[Job], Any]) -> str:
    """Run work(job) in a thread. Its return value becomes the job's result."""
    jid = "j" + secrets.token_hex(6)
    at = now_iso()
    with store.connect() as con:
        con.execute("INSERT INTO jobs(id, kind, created_at, updated_at) VALUES (?, ?, ?, ?)", (jid, kind, at, at))
    job = Job(store, jid)

    def run() -> None:
        try:
            job._set(result_json=json.dumps(work(job)), state="done")
        except JobError as exc:
            job._set(error_json=json.dumps({"message": exc.message, "fix": exc.fix}), state="failed")
        except Exception:
            traceback.print_exc()
            job._set(error_json=json.dumps({"message": "Something went wrong.", "fix": "Try again."}), state="failed")

    threading.Thread(target=run, name=f"job-{kind}", daemon=True).start()
    return jid


def get(store: Any, jid: str) -> dict[str, Any] | None:
    with store.connect() as con:
        r = con.execute("SELECT * FROM jobs WHERE id = ?", (jid,)).fetchone()
    if not r:
        return None
    return {"id": r["id"], "kind": r["kind"], "state": r["state"], "done": r["done"], "total": r["total"], "note": r["note"],
            "result": json.loads(r["result_json"] or "null"), "error": json.loads(r["error_json"] or "null")}


def fail_stale(store: Any) -> None:
    """At start: a job still 'running' belonged to a process that is gone."""
    with store.connect() as con:
        con.execute("UPDATE jobs SET state = 'failed', error_json = ? WHERE state = 'running'",
                    (json.dumps({"message": "Stopped when the app closed.", "fix": "Try again."}),))
