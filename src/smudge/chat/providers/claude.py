"""Claude Code. One `claude -p` process per open chat, kept running between messages (stream-json both ways)."""
from __future__ import annotations

import base64
import json
import queue
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .base import Ask, Done, Pipe, Provider, ProviderError, Turn, explain, find, quick
from ..toolserver import ToolServer

SIGNIN = "Run `claude` in a terminal once and sign in."


class Live:
    def __init__(self) -> None:
        self.q: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.pipe: Pipe | None = None
        self.key: Any = None
        self.model = ""
        self.ref = ""
        self.turn: Turn | None = None
        self.url = ""


class ClaudeCode(Provider):
    id, name = "claude", "Claude Code"

    def __init__(self, cwd: Path, tools: ToolServer, binary: str | None = None):
        self.cwd, self.tools, self.binary = cwd, tools, binary
        self.live: dict[str, Live] = {}
        self.lock = threading.Lock()

    def bin(self) -> str | None:
        return self.binary or find("claude")

    # ---- what is there ----
    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "name": self.name, "installed": False, "signed_in": False, "models": [],
                               "note": "Runs on your Claude plan. This chat is saved here, not in the Claude app."}
        b = self.bin()
        if not b:
            return out | {"fix": "Install Claude Code from claude.com/claude-code, then sign in."}
        out["installed"] = True
        code, said = quick([b, "auth", "status"], self.cwd)
        try:
            out["signed_in"] = bool(json.loads(said[said.index("{"):said.rindex("}") + 1]).get("loggedIn"))
        except ValueError:
            out["signed_in"] = code == 0
        if not out["signed_in"]:
            return out | {"fix": SIGNIN}
        out["models"] = [m for m in self._models(b) if m["id"] != "default"]
        out["default"] = next((m["id"] for m in out["models"] if m["id"] == "sonnet"), out["models"][0]["id"] if out["models"] else "sonnet")
        return out

    def _models(self, b: str) -> list[dict[str, Any]]:
        got: queue.Queue[dict[str, Any] | None] = queue.Queue()
        pipe = Pipe([b, "-p", *self._base()], self.cwd, got.put)
        try:
            pipe.send({"type": "control_request", "request_id": "init", "request": {"subtype": "initialize"}})
            end = time.monotonic() + 20
            while time.monotonic() < end:
                m = got.get(timeout=20)
                if m is None:
                    break
                if m.get("type") == "control_response":
                    return [{"id": x["value"], "name": x.get("displayName") or x["value"], "hint": x.get("description") or "",
                             **({"efforts": x["supportedEffortLevels"], "default_effort": "medium"} if x.get("supportedEffortLevels") else {})}
                            for x in m["response"].get("response", {}).get("models") or []]
        except queue.Empty:
            pass
        finally:
            pipe.close()
        return [{"id": "sonnet", "name": "Sonnet"}, {"id": "opus", "name": "Opus"}, {"id": "haiku", "name": "Haiku"}]      # names the tool always takes

    @staticmethod
    def _base() -> list[str]:
        return ["--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--no-chrome", "--strict-mcp-config", "--setting-sources", "",
                "--tools", "", "--disable-slash-commands"]

    # ---- one message ----
    def run(self, ask: Ask, turn: Turn) -> Done:
        b = self.bin()
        if not b:
            raise ProviderError("Claude Code is not installed.", "Install it, or pick another provider.")
        live = self._open(b, ask, turn)
        content: list[dict[str, Any]] = [{"type": "text", "text": ask.history}] if ask.history else []
        for f in ask.files:
            if f.text is not None:
                content.append({"type": "text", "text": f'<file name="{f.name}">\n{f.text}\n</file>'})
            else:
                kind = "document" if f.type == "application/pdf" else "image"
                content.append({"type": kind, "source": {"type": "base64", "media_type": f.type, "data": base64.b64encode(f.path.read_bytes()).decode()}})
        content.append({"type": "text", "text": ask.text})
        live.pipe.send({"type": "user", "message": {"role": "user", "content": content}})            # type: ignore[union-attr]
        try:
            return self._listen(live, turn)
        except ProviderError:
            self.forget(ask.thread)
            raise

    def _open(self, b: str, ask: Ask, turn: Turn) -> Live:
        key = (ask.effort, ask.system, json.dumps(ask.tools), ask.ref)
        with self.lock:
            live = self.live.get(ask.thread)
        if live and live.pipe and live.pipe.alive and live.key == key:
            if live.model != ask.model:
                live.pipe.send({"type": "control_request", "request_id": uuid.uuid4().hex, "request": {"subtype": "set_model", "model": ask.model}})
                live.model = ask.model
            while not live.q.empty():
                live.q.get_nowait()
            live.turn = turn
            return live
        self.forget(ask.thread)
        live = Live()
        live.turn, live.model, live.ref = turn, ask.model, ask.ref or str(uuid.uuid4())
        live.key = (*key[:3], live.ref)
        live.url = self.tools.add(ask.tools, lambda name, args: live.turn.call(name, args))          # type: ignore[union-attr]
        cmd = [b, "-p", *self._base(), "--include-partial-messages", "--thinking-display", "summarized", "--model", ask.model,
               *(["--effort", ask.effort] if ask.effort else []), "--system-prompt", ask.system,
               "--mcp-config", json.dumps({"mcpServers": {"app": {"type": "http", "url": live.url}}}), "--allowedTools", "mcp__app__*", "--permission-mode", "dontAsk",
               *(["--resume", ask.ref] if ask.ref else ["--session-id", live.ref])]
        live.pipe = Pipe(cmd, self.cwd, live.q.put)
        with self.lock:
            self.live[ask.thread] = live
        return live

    def _listen(self, live: Live, turn: Turn) -> Done:
        blocks: dict[int, dict[str, Any]] = {}
        resets, limited = None, False
        while True:
            m = live.q.get()
            if m is None:
                if turn.stopping.is_set():
                    return Done("stopped", live.ref)
                raise explain(self.name, live.pipe.errors, SIGNIN, resets)                           # type: ignore[union-attr]
            kind = m.get("type")
            if kind == "stream_event":
                self._stream(m["event"], blocks, turn)
            elif kind == "user":
                for c in m["message"]["content"] if isinstance(m.get("message", {}).get("content"), list) else []:
                    if c.get("type") == "tool_result":
                        turn.tool_end(c["tool_use_id"], bool(c.get("is_error")))
            elif kind == "rate_limit_event":
                info = m.get("rate_limit_info") or {}
                limited = info.get("status") == "rejected"
                resets = info.get("resetsAt") if limited else None
            elif kind == "result":
                if m.get("is_error") or m.get("subtype") != "success":
                    if turn.stopping.is_set():
                        return Done("stopped", live.ref, self._usage(m), self._command(live))
                    raw = " ".join(map(str, m.get("errors") or [])) or str(m.get("result") or m.get("subtype") or "")
                    raise explain(self.name, ("usage limit reached " if limited else "") + raw, SIGNIN, resets)
                return Done("done", live.ref, self._usage(m), self._command(live))

    @staticmethod
    def _stream(e: dict[str, Any], blocks: dict[int, dict[str, Any]], turn: Turn) -> None:
        t = e.get("type")
        if t == "content_block_start":
            b = blocks[e["index"]] = {"json": ""} | e["content_block"]
            if b["type"] == "thinking":
                turn.think()
            elif b["type"] == "tool_use":
                turn.tool_start(b["id"], b["name"].removeprefix("mcp__app__"))
        elif t == "content_block_delta":
            d = e["delta"]
            if d["type"] == "text_delta":
                turn.text(d["text"])
            elif d["type"] == "thinking_delta":
                turn.think(d.get("thinking") or "")
            elif d["type"] == "input_json_delta":
                blocks[e["index"]]["json"] += d["partial_json"]
        elif t == "content_block_stop":
            b = blocks.pop(e["index"], None)
            if b and b["type"] == "tool_use":
                try:
                    turn.tool_start(b["id"], b["name"].removeprefix("mcp__app__"), json.loads(b["json"] or "{}"))
                except ValueError:
                    pass

    @staticmethod
    def _usage(m: dict[str, Any]) -> dict[str, int] | None:
        u = m.get("usage") or {}
        cached = u.get("cache_read_input_tokens") or 0
        prompt = (u.get("input_tokens") or 0) + cached + (u.get("cache_creation_input_tokens") or 0)
        window = max((v.get("contextWindow") or 0 for v in (m.get("modelUsage") or {}).values()), default=0)
        return {"prompt": prompt, "cached": cached, "output": u.get("output_tokens") or 0, "window": window} if prompt else None

    @staticmethod
    def _command(live: Live) -> str:
        cmd = live.pipe.cmd                                                                          # type: ignore[union-attr]
        hide = {"--system-prompt": "<system>", "--mcp-config": "<tools on this computer>", "--model": live.model}
        return " ".join(["claude"] + [hide.get(cmd[i - 1], repr(c) if not c else c) for i, c in enumerate(cmd) if i])

    # ---- stop, close ----
    def stop(self, thread: str) -> None:
        live = self.live.get(thread)
        if live and live.pipe:
            live.pipe.send({"type": "control_request", "request_id": uuid.uuid4().hex, "request": {"subtype": "interrupt"}})

    def forget(self, thread: str) -> None:
        with self.lock:
            live = self.live.pop(thread, None)
        if live:
            self.tools.drop(live.url)
            if live.pipe:
                threading.Thread(target=live.pipe.close, daemon=True).start()

    def rest(self, seconds: float) -> None:
        for tid, live in list(self.live.items()):
            if live.pipe and time.monotonic() - live.pipe.used >= seconds:
                with self.lock:
                    self.live.pop(tid, None)
                self.tools.drop(live.url)
                live.pipe.close()
