"""Misses and one question's page. Owner: core."""
from __future__ import annotations

from typing import Any

from smudge import make, sets, study
from smudge.api.http import ApiError, Request, Routes

routes = Routes()


def number(req: Request, name: str, default: int) -> int:
    v = req.query.get(name, "")
    return int(v) if v.isdigit() else default


@routes.get("/api/review")
def review(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return study.review(rec, req.query.get("state") or "due", req.query.get("scope"), number(req, "limit", 50), number(req, "offset", 0))


@routes.get("/api/answers")
def answers(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return study.everything(rec)


@routes.get("/api/answers/named")
def named(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return {"answers": study.named(rec, [i for i in (req.query.get("ids") or "").split(",") if i])}


@routes.post("/api/review/prove")
def prove(req: Request) -> dict[str, Any]:
    ids, request = req.need("ids", "request")
    if not isinstance(ids, list):
        raise ApiError(400, "That list of misses is not readable.", "Reload the page.")
    n = req.json().get("n")
    with sets.opened(req.store) as rec:
        return study.prove(rec, [str(i) for i in ids], max(1, min(30, n if isinstance(n, int) else 10)), str(request))


@routes.get("/api/review/:id")
def miss(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        m = study.one_miss(rec, req.params["id"])
        return {"miss": m, "page": study.question_page(rec, m["question_id"])}


@routes.patch("/api/review/:id")
def cause(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return study.set_cause(rec, req.params["id"], req.json())


@routes.get("/api/questions/:id")
def question(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        study.need_met(rec, req.params["id"])
        return study.question_page(rec, req.params["id"])


@routes.post("/api/questions/:id/like")
def like(req: Request) -> dict[str, Any]:
    [request] = req.need("request")
    with sets.opened(req.store) as rec:
        found = study.like(rec, req.params["id"], str(request))
        if found:
            return {"set": found}
    it = req.store.get_item(req.params["id"])
    return {"job": make.start(req.store, f"{it['type']}.{it['subtype']}" if it["subtype"] else it["type"], 1, str(request), like=it)}
