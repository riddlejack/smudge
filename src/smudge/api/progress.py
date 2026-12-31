"""Where points go, and official scores. Owner: core."""
from __future__ import annotations

import json
import secrets
from datetime import date
from typing import Any

from smudge import db, record, sets
from smudge.look import look
from smudge.api.http import ApiError, Request, Routes

routes = Routes()


@routes.get("/api/progress")
def progress(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return rec.progress() | {"look": look(rec)}


@routes.post("/api/scores")
def add_score(req: Request) -> dict[str, Any]:
    day, name = req.need("date", "name")
    b = req.json()
    try:
        day = date.fromisoformat(str(day)).isoformat()
        total = None if b.get("total") in (None, "") else int(b["total"])
        parts = {str(k): int(v) for k, v in (b.get("sections") or {}).items() if v not in (None, "")}
    except (TypeError, ValueError, AttributeError):
        raise ApiError(400, "That date or score is not readable.", "Use whole numbers.") from None
    with sets.opened(req.store) as rec:
        low, high = rec.pack.scale.get("min"), rec.pack.scale.get("max")
        if total is not None and low is not None and high is not None and not low <= total <= high:
            raise ApiError(400, f"A {rec.pack.name} score is {low} to {high}.")
        if set(parts) - set(rec.pack.section_by_id):
            raise ApiError(400, "That section is not in this test.")
        sid = "k" + secrets.token_hex(6)
        rec.con.execute("INSERT INTO scores VALUES (?,?,?,?,?,?,?)", (sid, rec.pack.id, day, str(name).strip()[:80], total, json.dumps(parts), db.now_iso()))
        return next(s for s in record.scores(rec.con, rec.pack.id) if s["id"] == sid)


@routes.delete("/api/scores/:id")
def delete_score(req: Request) -> dict[str, Any]:
    with req.store.transaction() as con:
        con.execute("DELETE FROM scores WHERE id = ?", (req.params["id"],))
    return {"ok": True}
