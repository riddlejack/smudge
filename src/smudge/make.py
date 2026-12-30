"""New questions on request. The quant and verbal lanes write them; everything they return is checked here before it is kept."""
from __future__ import annotations

import json
import secrets
from typing import Any

from smudge import db, items, jobs, sets
from smudge.api.http import ApiError
from smudge.store import Store


def secrets_id() -> str:
    return "r" + secrets.token_hex(8)


def _met(rec: Any) -> set[str]:
    """Families not to write again: met ones, and ones already waiting in the bank."""
    return {r[0] for r in rec.con.execute("SELECT id FROM families WHERE exam_id = ?", (rec.pack.id,))}


def _keep(store: Store, pack: Any, made: list[dict[str, Any]]) -> list[str]:
    kept = []
    with store.transaction() as con:
        for it in made:
            p = it.get("passage") and con.execute("SELECT body, parts_json FROM passages WHERE id = ?", (it["passage"],)).fetchone()
            known = {it["passage"]: {"body": p["body"], "parts": json.loads(p["parts_json"])}} if p else {}
            if items.check_item(it, pack, known) or it["source"]["origin"] != "generated":
                continue
            store.put_item(con, it, p["body"] if p else "")
            kept.append(it["id"])
    return kept


def _work(store: Store, scope: str, n: int, like: dict[str, Any] | None, then: Any) -> Any:
    def work(job: jobs.Job) -> Any:
        with store.connect() as con:
            rec = sets.Record.of(store, con)
            avoid, section, pack = _met(rec), rec.names.section[scope], rec.pack
        mod, kind = sets.maker(section, scope, pack.id)
        job.step(0, n, "Writing and checking")
        args = {"like": like} | ({"job": job} if kind == "ai" else {})
        made = mod.make(pack.id, scope, n, avoid, **args)
        if not made:
            raise jobs.JobError("Every kind of question we can write here is already in your list.", "Do the new ones, or the same kinds with new numbers.")
        ids = _keep(store, pack, made)
        if not ids:
            raise jobs.JobError("None of the new questions passed the check.", "Try again, or pick another topic.")
        return then(ids)
    return work


def start(store: Store, scope: str, n: int, request: str, like: dict[str, Any] | None = None) -> str:
    """A job that makes n questions. The same request gives the same job. `like` makes the result a one-card set."""
    with store.connect() as con:
        old = con.execute("SELECT result_json FROM requests WHERE id = ?", (request,)).fetchone()
        rec = sets.Record.of(store, con)
        section = rec.names.section.get(scope)
        if old:
            return json.loads(old[0])
        if not section:
            raise ApiError(404, "That topic is not in this test.")
        if not sets.maker(section, scope, rec.pack.id):
            raise ApiError(409, "New questions cannot be made for this topic yet.", "Try a topic near it.")

    def then(ids: list[str]) -> dict[str, Any]:
        if not like:
            return {"made": len(ids), "scope": scope}
        with sets.opened(store) as rec:
            return {"set_id": sets.start(rec, intent="pick", ids=ids[:1], request=f"{request}:set")["id"]}

    jid = jobs.start(store, "make", _work(store, scope, max(1, min(20, n)), like, then))
    with store.connect() as con:
        con.execute("INSERT OR IGNORE INTO requests VALUES (?, ?, ?)", (request, json.dumps(jid), db.now_iso()))
    return jid
