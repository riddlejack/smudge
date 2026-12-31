"""The student's own changes to the app: see them, try one, keep it, undo it. Making one is the tutor's `change` tool."""
from __future__ import annotations

from typing import Any

from smudge import mine
from smudge.api.http import ApiError, Request, Routes

routes = Routes()
DOES = {"try": "trying", "keep": "kept", "undo": "undone"}


@routes.get("/api/mine")
def every(req: Request) -> dict[str, Any]:
    return {"changes": [v for v in reversed(mine.every(req.store)) if v["state"] != "draft"], "trying": next((v for v in mine.every(req.store) if v["state"] == "trying"), None)}


@routes.get("/api/mine/:id")
def one(req: Request) -> dict[str, Any]:
    return mine.one(req.store, req.params["id"])


@routes.post("/api/mine/:id/:do")
def move(req: Request) -> dict[str, Any]:
    if req.params["do"] not in DOES:
        raise ApiError(404, "Try it, keep it or undo it.")
    return mine.move(req.store, req.params["id"], DOES[req.params["do"]])
