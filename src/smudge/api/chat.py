"""The tutor's routes. The work is in chat/ (engine.py); this only maps HTTP to it. Event and thread shapes: web/src/chatkit/types.ts. Owner: chat."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote, unquote

from smudge.api.http import ApiError, Reply, Request, Routes, sse
from smudge.chat import Chat, ChatError

routes = Routes()
_lock = threading.Lock()


def chat(req: Request) -> Chat:
    """One per record: the sample student has their own chats."""
    from smudge.chat.adapter import build        # here, because it uses the modules this package is still loading
    with _lock:
        made = req.app.extra.setdefault("chat", {})
        key = str(req.store.db_path)
        if key not in made:
            made[key] = build(req.store)
        return made[key]


def _route(method: str, path: str, upload: bool = False) -> Callable:
    def deco(fn: Callable[[Chat, Request], Any]) -> Callable:
        def handler(req: Request) -> Any:
            try:
                return fn(chat(req), req)
            except ChatError as e:
                raise ApiError(e.status, e.message, e.fix, e.code) from None
        routes.add(method, path, upload)(handler)
        return fn
    return deco


T = "/api/chat/threads/:id"


@_route("GET", "/api/chat/providers")
def providers(c: Chat, req: Request) -> Any:
    return c.status(fresh=req.query.get("fresh") == "1")


@_route("POST", "/api/chat/providers/:id/key")
def key(c: Chat, req: Request) -> Any:
    p = c.providers.get(req.params["id"])
    if not hasattr(p, "set_key"):
        raise ApiError(404, "That provider does not use a key.")
    p.set_key(req.json().get("key"))                                                                # type: ignore[union-attr]
    return next(x for x in c.status(fresh=True) if x["id"] == req.params["id"])


@_route("GET", "/api/chat/skills")
def skills(c: Chat, req: Request) -> Any:
    return c.skills()


@_route("GET", "/api/chat/threads")
def threads(c: Chat, req: Request) -> Any:
    return c.threads()


@_route("POST", "/api/chat/threads")
def create(c: Chat, req: Request) -> Any:
    return c.create(req.json())


@_route("GET", T)
def one(c: Chat, req: Request) -> Any:
    return c.open(req.params["id"])


@_route("PATCH", T)
def patch(c: Chat, req: Request) -> Any:
    return c.patch(req.params["id"], req.json())


@_route("POST", T + "/send")
def send(c: Chat, req: Request) -> Any:
    return c.send(req.params["id"], req.json())


@_route("POST", T + "/stop")
def stop(c: Chat, req: Request) -> Any:
    return c.stop(req.params["id"])


@_route("POST", T + "/answer")
def answer(c: Chat, req: Request) -> Any:
    ask, value = req.need("ask_id", "value")
    return c.answer(req.params["id"], ask, value)


@_route("POST", T + "/retry")
def retry(c: Chat, req: Request) -> Any:
    return c.retry(req.params["id"])


@_route("POST", T + "/edit")
def edit(c: Chat, req: Request) -> Any:
    b = req.json()
    return c.edit(req.params["id"], str(b.get("message_id")), b.get("text") or "", bool(b.get("fork")))


@_route("GET", T + "/events")
def events(c: Chat, req: Request) -> Any:
    after = req.headers.get("Last-Event-ID") or req.query.get("after") or "0"
    c.row(req.params["id"])                                                                         # a 404 before the stream starts
    return sse(c.follow(req.params["id"], int(after) if after.lstrip("-").isdigit() else 0))


@_route("GET", T + "/sent/:turn")
def sent(c: Chat, req: Request) -> Any:
    return c.sent(req.params["id"], req.params["turn"])


@_route("GET", "/api/chat/events")
def watch(c: Chat, req: Request) -> Any:
    return sse(c.watch())


@_route("POST", "/api/chat/attachments", upload=True)
def attach(c: Chat, req: Request) -> Any:
    return c.attach(req.body, unquote(req.headers.get("X-Filename") or "file"))


@_route("GET", "/api/chat/attachments/:id")
def attachment(c: Chat, req: Request) -> Any:
    f = c.attachment(req.params["id"])
    inline = f["type"].startswith("image/") or f["type"] == "application/pdf"
    return Reply(Path(f["path"]), type=f["type"], headers={"Content-Disposition": f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(f['name'])}",
                                                            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'", "Cache-Control": "private, max-age=86400"})
