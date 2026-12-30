"""Antigravity. One `agy acp` process serves every chat (Agent Client Protocol).

The agent file in our folder replaces the coding prompt and every built-in tool. With that alone our own tools vanish too: since 1.6 this command
loads a client's tools through `call_mcp_tool`, which the bare agent does not have. `eagerMcpServers` offers them directly.
"""
from __future__ import annotations

import base64
import queue
import re
import threading
import time
from pathlib import Path
from typing import Any

from .base import Ask, Done, Pipe, Provider, ProviderError, Turn, explain, find, quick
from ..toolserver import ToolServer

SIGNIN = "Run `agy login` in a terminal."
EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")


class Antigravity(Provider):
    id, name = "agy", "Antigravity"

    def __init__(self, cwd: Path, tools: ToolServer, binary: str | None = None):
        self.cwd, self.tools, self.binary = cwd / "agy", tools, binary
        self.cwd.mkdir(parents=True, exist_ok=True)
        self.pipe: Pipe | None = None
        self.system: str | None = None
        self.lock = threading.RLock()
        self.n = 0
        self.waits: dict[int, queue.Queue[Any]] = {}
        self.turns: dict[str, queue.Queue[Any]] = {}
        self.now: dict[str, str] = {}                               # our thread -> session
        self.open: dict[str, dict[str, Any]] = {}                   # session -> {url, turn}

    def bin(self) -> str | None:
        return self.binary or find("agy")

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "name": self.name, "installed": False, "signed_in": False, "models": [],
                               "note": "Runs on your Antigravity plan. This chat also shows in `agy conversations`."}
        b = self.bin()
        if not b:
            return out | {"fix": "Install the Antigravity command line tool, then sign in."}
        out["installed"] = True
        code, said = quick([b, "models"], self.cwd)
        fam: dict[str, dict[str, Any]] = {}
        for mid, name in re.findall(r"^([\w.-]+)\t(.+)$", said, re.M):
            root, _, effort = mid.rpartition("-")
            if effort not in EFFORTS:
                root, effort = mid, ""
            f = fam.setdefault(root, {"id": root, "name": re.sub(r"\s*\((%s)\)$" % "|".join(EFFORTS), "", name.strip(), flags=re.I), "efforts": []})
            if effort:
                f["efforts"].append(effort)
        for f in fam.values():
            f["efforts"].sort(key=EFFORTS.index)
            if f["efforts"]:
                f["default_effort"] = next((e for e in ("low", "medium") if e in f["efforts"]), f["efforts"][0])
            else:
                del f["efforts"]
        out["models"] = [f for f in fam.values() if "orchestrator" not in f["id"]]
        out["signed_in"] = code == 0 and bool(out["models"])
        if not out["signed_in"]:
            return out | {"fix": SIGNIN}
        out["default"] = out["models"][0]["id"]
        return out

    # ---- the process ----
    def _start(self, system: str) -> Pipe:
        with self.lock:
            if self.pipe and self.pipe.alive and (self.system == system or self.turns):
                return self.pipe
            b = self.bin()
            if not b:
                raise ProviderError("Antigravity is not installed.", "Install it, or pick another provider.")
            if self.pipe:
                self.pipe.close()
            agents = self.cwd / ".agents" / "agents"
            agents.mkdir(parents=True, exist_ok=True)
            (agents / "tutor.md").write_text("---\nname: tutor\ndescription: Tutor\nmainAgent: true\nsubagent: false\nexcludeDefaultComponents: true\ntools: []\n---\n" + system + "\n",
                                             encoding="utf-8")
            for s in self.open.values():
                self.tools.drop(s["url"])
            self.open.clear()
            self.system = system
            self.pipe = pipe = Pipe([b, "acp", "--agent", "tutor", "--sandbox"], self.cwd, self._on)
            self._req("initialize", {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False},
                                     "clientInfo": {"name": "tutor", "version": "1"}}, 30)
            return pipe

    def _on(self, m: dict[str, Any] | None) -> None:
        if m is None:
            for q in [*self.waits.values(), *self.turns.values()]:
                q.put(None)
        elif "method" not in m:
            q2 = self.waits.get(m.get("id"))                        # type: ignore[arg-type]
            if q2:
                q2.put(m)
        elif m["method"] == "session/request_permission":
            self._permit(m)
        elif "id" in m:
            self.pipe.send({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "Not available here."}})       # type: ignore[union-attr]
        else:
            q3 = self.turns.get((m.get("params") or {}).get("sessionId") or "")
            if q3:
                q3.put(m)

    def _permit(self, m: dict[str, Any]) -> None:
        """Our own tools are allowed. Anything else is not."""
        p = m["params"]
        ours = str(p["toolCall"].get("name") or "").startswith("mcp_app_")
        pick = next((o for o in p["options"] if o["kind"] == ("allow_once" if ours else "reject_once")), None)
        self.pipe.send({"jsonrpc": "2.0", "id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": pick["optionId"]} if pick else {"outcome": "cancelled"}}})   # type: ignore[union-attr]

    def _ask(self, method: str, params: dict[str, Any], q: queue.Queue[Any]) -> int:
        with self.lock:
            self.n += 1
            i = self.n
            self.waits[i] = q
        self.pipe.send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})                                          # type: ignore[union-attr]
        return i

    def _req(self, method: str, params: dict[str, Any], timeout: float = 45) -> dict[str, Any]:
        q: queue.Queue[Any] = queue.Queue()
        i = self._ask(method, params, q)
        try:
            m = q.get(timeout=timeout)
        except queue.Empty:
            raise ProviderError("Antigravity did not answer.", "Try again.") from None
        finally:
            self.waits.pop(i, None)
        if m is None:
            raise explain(self.name, self.pipe.errors if self.pipe else "", SIGNIN)
        if "error" in m:
            raise explain(self.name, f"{m['error'].get('message')} {m['error'].get('data') or ''}", SIGNIN)
        return m.get("result") or {}

    # ---- one message ----
    def run(self, ask: Ask, turn: Turn) -> Done:
        self._start(ask.system)
        sid = ask.ref
        if sid not in self.open:
            held: dict[str, Any] = {"turn": turn}
            held["url"] = self.tools.add(ask.tools, lambda name, args: held["turn"].call(name, {k: v for k, v in args.items() if k not in ("toolSummary", "toolAction")}))
            setup = {"cwd": str(self.cwd), "mcpServers": [{"type": "http", "name": "app", "url": held["url"], "headers": []}], "_meta": {"antigravity": {"eagerMcpServers": ["app"]}}}
            try:
                if sid:
                    self._req("session/resume", setup | {"sessionId": sid})
                else:
                    sid = self._req("session/new", setup)["sessionId"]
            except ProviderError:
                self.tools.drop(held["url"])
                raise
            self.open[sid] = held
        self.open[sid]["turn"] = turn
        self._req("session/set_model", {"sessionId": sid, "modelId": f"{ask.model}-{ask.effort}" if ask.effort else ask.model})
        blocks: list[dict[str, Any]] = [{"type": "text", "text": ask.text}]
        if ask.history:
            blocks.append({"type": "text", "text": ask.history})
        for f in ask.files:
            if f.text is not None:
                blocks.append({"type": "text", "text": f'<file name="{f.name}">\n{f.text}\n</file>'})
            else:
                data = base64.b64encode(f.path.read_bytes()).decode()
                blocks.append({"type": "image", "mimeType": f.type, "data": data} if f.type.startswith("image/")
                              else {"type": "resource", "resource": {"uri": f.path.as_uri(), "mimeType": f.type, "blob": data}})
        q: queue.Queue[Any] = queue.Queue()
        self.turns[sid], self.now[ask.thread] = q, sid
        i = self._ask("session/prompt", {"sessionId": sid, "prompt": blocks}, q)      # the answer arrives in order with the updates
        try:
            return self._listen(sid, i, q, turn)
        finally:
            self.waits.pop(i, None)
            self.turns.pop(sid, None)
            self.now.pop(ask.thread, None)

    def _listen(self, sid: str, i: int, q: queue.Queue[Any], turn: Turn) -> Done:
        window = 0
        while True:
            m = q.get()
            if m is None:
                if turn.stopping.is_set():
                    return Done("stopped", sid)
                raise explain(self.name, self.pipe.errors if self.pipe else "", SIGNIN)
            if m.get("id") == i and "method" not in m:
                if "error" in m:
                    raise explain(self.name, f"{m['error'].get('message')} {m['error'].get('data') or ''}", SIGNIN)
                r = m.get("result") or {}
                u = r.get("usage") or {}
                usage = {"prompt": u.get("inputTokens", 0) + u.get("cachedReadTokens", 0), "cached": u.get("cachedReadTokens", 0), "output": u.get("outputTokens", 0), "window": window} if u else None
                why = r.get("stopReason")
                if why == "refusal":
                    raise ProviderError("The model would not answer that.", "Ask it another way.")
                return Done("stopped" if why == "cancelled" else "done", sid, usage, "agy acp --agent tutor --sandbox")
            u = (m.get("params") or {}).get("update") or {}
            kind, text = u.get("sessionUpdate"), (u.get("content") or {}).get("text", "") if isinstance(u.get("content"), dict) else ""
            if kind == "agent_message_chunk":
                turn.text(text)
            elif kind == "agent_thought_chunk":
                turn.think(text)
            elif kind == "tool_call":
                turn.tool_start(u["toolCallId"], str(u.get("name") or "").removeprefix("mcp_app_"), {k: v for k, v in (u.get("args") or {}).items() if k not in ("toolSummary", "toolAction")})
            elif kind == "tool_call_update" and u.get("status") in ("completed", "failed"):
                turn.tool_end(u["toolCallId"], u["status"] == "failed")
            elif kind == "session_info_update" and u.get("title"):
                turn.title(u["title"])
            elif kind == "usage_update":
                window = u.get("size") or window

    # ---- stop, close ----
    def stop(self, thread: str) -> None:
        sid = self.now.get(thread)
        if sid and self.pipe:
            self.pipe.send({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": sid}})

    def rest(self, seconds: float) -> None:
        with self.lock:
            if self.pipe and not self.turns and time.monotonic() - self.pipe.used >= seconds:
                self.pipe.close()
                self.pipe = None

    def close(self) -> None:
        self.turns.clear()
        self.rest(0)
