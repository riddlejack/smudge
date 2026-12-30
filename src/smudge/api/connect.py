"""Use it inside Claude, ChatGPT and Codex: install steps, chat exports, and MCP over HTTP. Owner: connect."""
from __future__ import annotations

import hmac
import json
from typing import Any
from urllib.parse import unquote

from smudge import brand, jobs, mcp
from smudge.api.http import ApiError, Reply, Request, Routes
from smudge.connect import bundle, chats, clients

routes = Routes()


@routes.get("/api/connect")
def connect(req: Request) -> Any:
    return {"clients": clients.clients(req.store), "chats": chats.kept(req.store), "ask": clients.ask()}


@routes.get("/api/connect/:client/file")
def file(req: Request) -> Any:
    if req.params["client"] != "claude-desktop":
        raise ApiError(404, "That app has no file to open.", "Use the steps on Sources.")
    bundle.refresh(req.store, create=True)
    return Reply(bundle.build(req.store.data_dir), type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{brand.SLUG}.mcpb"'})


def _run(store: Any, kind: str, work: Any) -> dict[str, str]:
    def go(job: jobs.Job) -> Any:
        try:
            return work(job)
        except chats.ExportError as e:
            raise jobs.JobError(e.message, e.fix) from None
    return {"job": jobs.start(store, kind, go)}


@routes.post("/api/connect/chats", upload=True)
def read_chats(req: Request) -> Any:
    name, data = unquote(req.headers.get("X-Filename") or "export.zip")[:200], req.body
    if not data:
        raise ApiError(400, "That file is empty.", "Choose the zip as it was sent to you.")
    return _run(req.store, "chats", lambda job: chats.read(req.store, name, data, job.step))


@routes.post("/api/connect/chats/:id/keep")
def keep_chats(req: Request) -> Any:
    ids = req.json().get("ids")
    if not isinstance(ids, list) or not ids:
        raise ApiError(400, "No chats are ticked.", "Tick at least one.")
    return _run(req.store, "keep-chats", lambda job: chats.keep(req.store, req.params["id"], [str(i) for i in ids], job.step))


@routes.delete("/api/connect/chats/:id")
def drop_chats(req: Request) -> Any:
    try:
        chats.drop(req.store, req.params["id"])
    except chats.ExportError as e:
        raise ApiError(404, e.message, e.fix) from None
    return {"ok": True}


@routes.post("/mcp/:token")
def rpc(req: Request) -> Any:
    if not hmac.compare_digest(req.params["token"].encode(), req.app.secrets["mcp_token"].encode()):
        raise ApiError(401, "That connector link is not valid.", "Copy it again from Sources.")
    session, msg = mcp.Session.from_token(req.headers.get("Mcp-Session-Id")), req.json()
    out = mcp.handle_rpc(req.store, msg, session)
    if out is None:
        return Reply(status=202)
    head = {"Mcp-Session-Id": session.token()} if msg.get("method") == "initialize" else {}
    return Reply(json.dumps(out, ensure_ascii=False).encode(), type="application/json", headers=head)
