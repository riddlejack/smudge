"""Sets of questions, their cards and answers, and timed sections. The rules are in deal.py and sets.py. Owner: core."""
from __future__ import annotations

from typing import Any

from smudge import sets
from smudge.api.http import ApiError, Request, Routes

routes = Routes()


def pos_of(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError, OverflowError):
        raise ApiError(400, "Say which card.") from None


@routes.get("/api/sets")
def open_sets(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return {"sets": sets.open_sets(rec)}


@routes.post("/api/sets")
def start(req: Request) -> dict[str, Any]:
    b = req.json()
    req.need("intent", "request")
    with sets.opened(req.store) as rec:
        return sets.start(rec, intent=b["intent"], scope=b.get("scope") or None, n=b.get("n") or 10, ids=b.get("ids"), request=str(b["request"]))


@routes.get("/api/sets/:id")
def one(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return sets.view(rec, req.params["id"])


@routes.post("/api/sets/:id/shown")
def shown(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        sets.shown(rec, req.params["id"], pos_of(req.json().get("pos")))
    return {"ok": True}


@routes.post("/api/sets/:id/answer")
def answer(req: Request) -> dict[str, Any]:
    b = req.json()
    with sets.opened(req.store) as rec:
        return sets.answer(rec, req.params["id"], pos=pos_of(b.get("pos")), given=b.get("given", sets.MISSING), clear=b.get("clear") is True, seconds=b.get("seconds"), confidence=b.get("confidence"), request=b.get("request"))


@routes.post("/api/sets/:id/reveal")
def reveal(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return sets.give_up(rec, req.params["id"], pos_of(req.json().get("pos")))


@routes.patch("/api/sets/:id/cards/:pos")
def patch(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        sets.patch_card(rec, req.params["id"], pos_of(req.params["pos"]), req.json())
    return {"ok": True}


@routes.post("/api/sets/:id/close")
def close(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return sets.close(rec, req.params["id"])


@routes.get("/api/sets/:id/result")
def result(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return sets.result(rec, req.params["id"])


@routes.post("/api/sections")
def create_section(req: Request) -> dict[str, Any]:
    b = req.json()
    req.need("section", "request")
    factor = float(req.store.get_setting("time_factor", 1.0))
    with sets.opened(req.store) as rec:
        return sets.start_section(rec, section=b["section"], factor=factor, test_id=b.get("test_id"), test_section=b.get("test_section"), request=str(b["request"]))


@routes.post("/api/sections/:id/start")
def begin(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return sets.begin(rec, req.params["id"])


@routes.post("/api/sections/:id/finish")
def finish(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return sets.finish(rec, req.params["id"], blind=bool(req.json().get("blind")))
