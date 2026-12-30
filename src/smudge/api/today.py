"""One next action, and the weeks to test day. The rules are in plan.py. Owner: core."""
from __future__ import annotations

from typing import Any

from smudge import plan, sets
from smudge.api.http import Request, Routes

routes = Routes()


@routes.get("/api/today")
def today(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return plan.today(rec)


@routes.get("/api/plan")
def weeks(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        return plan.plan(rec)
