"""The student's own changes to the app: see them, try one, keep it, undo it. Making one is the tutor's `change` tool."""
from __future__ import annotations

from typing import Any

from smudge import mine
from smudge.api.http import ApiError, Request, Routes

routes = Routes()
DOES = {"try": "trying", "keep": "kept", "undo": "undone"}


@routes.get("/api/mine")
def every(req: Request) -> dict[str, Any]:
    all_ = mine.every(req.store)
    slim = lambda v: v and {k: v[k] for k in ("id", "say", "state", "at")}  # noqa: E731
    return {"live": [v["id"] for v in mine.live(req.store) if v["js"].strip()], "changes": [slim(v) for v in reversed(all_) if v["state"] != "draft"], "trying": slim(next((v for v in all_ if v["state"] == "trying"), None)),
            "draft": slim(all_[-1]) if all_ and all_[-1]["state"] == "draft" else None}


@routes.post("/api/mine/page")
def page(req: Request) -> dict[str, Any]:
    """An outline of the page that is open, so the tutor can name its parts. Kept in memory only."""
    b = req.json()
    mine.saw(req.store, str(b.get("path") or "/"), str(b.get("outline") or ""))
    return {"ok": True}


@routes.get("/api/mine/:id")
def one(req: Request) -> dict[str, Any]:
    return mine.one(req.store, req.params["id"])


@routes.post("/api/mine/:id/:do")
def move(req: Request) -> dict[str, Any]:
    if req.params["do"] not in DOES:
        raise ApiError(404, "Try it, keep it or undo it.")
    return mine.move(req.store, req.params["id"], DOES[req.params["do"]])
