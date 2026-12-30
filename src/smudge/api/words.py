"""Words with spaced review. Owner: core."""
from __future__ import annotations

from typing import Any

from smudge import sets, study
from smudge.api.http import ApiError, Request, Routes
from smudge.api.review import number

routes = Routes()


@routes.get("/api/words")
def words(req: Request) -> dict[str, Any]:
    q = req.query
    with sets.opened(req.store) as rec:
        return study.words(rec, q.get("state", ""), q.get("list", ""), q.get("q", ""), number(req, "limit", 50), number(req, "offset", 0))


@routes.get("/api/words/next")
def next_words(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return {"words": study.next_words(rec, number(req, "n", 20), req.query.get("list", ""))}


@routes.post("/api/words/:id/grade")
def grade(req: Request) -> dict[str, Any]:
    b = req.json()
    with sets.opened(req.store) as rec:
        return study.grade_word(rec, req.params["id"], b.get("grade"), b.get("ms"), b.get("request"))


@routes.post("/api/words")
def add(req: Request) -> dict[str, Any]:
    [new] = req.need("words")
    if not isinstance(new, list) or not all(isinstance(w, (dict, str)) for w in new):
        raise ApiError(400, "Send a list of words.")
    with sets.opened(req.store) as rec:
        return study.add_words(rec, new, req.json().get("list"))


@routes.patch("/api/words/:id")
def patch(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return study.patch_word(rec, req.params["id"], req.json())
