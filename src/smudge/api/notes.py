"""Notes, what the tutor learned, and "something is wrong". Owner: core."""
from __future__ import annotations

from typing import Any

from smudge import sets, study
from smudge.api.http import Request, Routes
from smudge.api.review import number
from smudge.contract import iso_utc

routes = Routes()


@routes.get("/api/notes")
def notes(req: Request) -> dict[str, Any]:
    q = req.query
    with sets.opened(req.store) as rec:
        return {"notes": study.notes(rec, q.get("kind", ""), q.get("question_id", ""), q.get("scope", ""), number(req, "limit", 100))}


@routes.post("/api/notes")
def add(req: Request) -> dict[str, Any]:
    b = req.json()
    with sets.opened(req.store) as rec:
        return study.add_note(rec, b.get("text"), b.get("kind") or "note", question_id=b.get("question_id"), answer_id=b.get("answer_id"), topic=b.get("topic"))


@routes.patch("/api/notes/:id")
def edit(req: Request) -> dict[str, Any]:
    [text] = req.need("text")
    with sets.opened(req.store) as rec:
        study.one_note(rec, req.params["id"])
        rec.con.execute("UPDATE notes SET text = ?, updated_at = ? WHERE id = ?", (str(text).strip()[:8000], iso_utc(rec.now), req.params["id"]))
        return study.one_note(rec, req.params["id"])


@routes.delete("/api/notes/:id")
def delete(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        rec.con.execute("UPDATE notes SET text = '', deleted_at = ? WHERE id = ?", (iso_utc(rec.now), req.params["id"]))
    return {"ok": True}


@routes.get("/api/feedback")
def feedback(req: Request) -> dict[str, Any]:
    with req.store.connect() as con:
        return {"feedback": [study.feedback_out(r) for r in con.execute("SELECT * FROM feedback ORDER BY created_at DESC LIMIT 200")]}


@routes.post("/api/feedback")
def add_feedback(req: Request) -> dict[str, Any]:
    kind, text = req.need("kind", "text")
    b = req.json()
    with sets.opened(req.store) as rec:
        return study.add_feedback(rec, kind, text, b.get("question_id"), b.get("screen"))
