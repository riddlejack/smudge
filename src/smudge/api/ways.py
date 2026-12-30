"""Ways to study: a topic's page, cards, quick rounds, lessons, sets of your own and full tests. The rules are in ways_run.py. Owner: practice."""
from __future__ import annotations

from typing import Any

from smudge import sets, ways_run
from smudge.api.http import ApiError, Request, Routes
from smudge.api.review import number

routes = Routes()


@routes.get("/api/topics/:scope")
def topic(req: Request) -> dict[str, Any]:
    from smudge.api.practice import groups_of, topics_of
    with sets.opened(req.store) as rec:
        scope = ways_run.need_scope(rec, req.params["scope"])
        topic = topics_of(rec)
        t = topic(scope)
        if scope == t["section"]:               # a section's own page lists its topics, as a topic's lists its kinds
            t["children"] = [topic(x["id"]) for x in rec.pack.types if x["section"] == scope]
        return ways_run.topic_page(rec, scope, t) | {"groups": groups_of(rec.pack.id)}


@routes.get("/api/ways")
def summary(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return ways_run.summary(rec)


@routes.get("/api/ways/cards")
def cards(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return ways_run.next_cards(rec, req.query.get("scope") or None, number(req, "n", 20), req.query.get("all") == "1")


@routes.post("/api/ways/cards/:id/grade")
def grade(req: Request) -> dict[str, Any]:
    b = req.json()
    with sets.opened(req.store) as rec:
        return ways_run.grade_card(rec, req.params["id"], b.get("grade"), b.get("ms"), str(b.get("request") or "") or None)


@routes.get("/api/ways/spot")
def spot(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return ways_run.spot_round(rec, req.query.get("scope") or "")


@routes.post("/api/ways/spot/:id")
def check_spot(req: Request) -> dict[str, Any]:
    b = req.json()
    with sets.opened(req.store) as rec:
        return ways_run.check_spot(rec, req.params["id"], b.get("given"), b.get("ms"), b.get("round"), str(b.get("request") or "") or None)


@routes.post("/api/ways/lesson")
def lesson(req: Request) -> dict[str, Any]:
    scope, request = req.need("scope", "request")
    with sets.opened(req.store) as rec:
        return ways_run.start_lesson(rec, scope, str(request))


@routes.post("/api/sets/:id/step")
def step(req: Request) -> dict[str, Any]:
    b = req.json()
    try:
        pos, k, given = int(b["pos"]), int(b["step"]), int(b["given"])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ApiError(400, "Say which step and what you picked.") from None
    with sets.opened(req.store) as rec:
        return ways_run.check_step(rec, req.params["id"], pos, k, given)


@routes.post("/api/ways/build/count")
def count(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return ways_run.build_count(rec, req.json())


@routes.post("/api/ways/build")
def build(req: Request) -> dict[str, Any]:
    req.need("request")
    with sets.opened(req.store) as rec:
        return ways_run.build(rec, req.json(), float(req.store.get_setting("time_factor", 1.0)))


@routes.get("/api/ways/test")
def test_offer(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return ways_run.test_offer(rec)


@routes.post("/api/tests")
def build_test(req: Request) -> dict[str, Any]:
    request = req.need("request")
    with sets.opened(req.store) as rec:
        return ways_run.build_test(rec, str(request[0] if isinstance(request, (list, tuple)) else request))


@routes.delete("/api/tests/:id")
def drop_test(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        ways_run.drop_test(rec, req.params["id"])
    return {"ok": True}
