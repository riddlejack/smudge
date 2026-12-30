"""Codex. One `codex app-server` process serves every chat. It calls our tools over the same pipe."""
from __future__ import annotations

import json
import os
import queue
import threading
import time
import tomllib
from pathlib import Path
from typing import Any

from .base import Ask, Done, Pipe, Provider, ProviderError, Turn, explain, find, quick

SIGNIN = "Run `codex login` in a terminal."
# Everything that puts tools or text of its own in the prompt. Names this version does not have are left out.
OFF = ("shell_tool", "unified_exec", "apps", "plugins", "remote_plugin", "image_generation", "browser_use", "browser_use_external", "computer_use", "in_app_browser", "memories", "goals",
       "multi_agent", "multi_agent_v2", "view_image", "sleep_tool", "tool_suggest", "worktrees", "collaboration_modes", "workspace_dependencies", "skill_mcp_dependency_install",
       "hooks", "model_catalog_in_context", "model_catalog_lookup", "in_app_local_automation", "sqlite")


class Codex(Provider):
    id, name = "codex", "Codex"

    def __init__(self, cwd: Path, client: str = "tutor", binary: str | None = None):
        self.cwd, self.client, self.binary = cwd, client, binary
        self.pipe: Pipe | None = None
        self.lock = threading.RLock()
        self.n = 0
        self.waits: dict[int, queue.Queue[dict[str, Any] | None]] = {}
        self.turns: dict[str, queue.Queue[dict[str, Any] | None]] = {}          # codex thread id -> its events while a reply runs
        self.now: dict[str, tuple[str, str]] = {}                               # our thread -> (codex thread, codex turn)
        self.known: dict[str, Any] = {}                                         # codex threads this process has open -> what they were opened with

    def bin(self) -> str | None:
        return self.binary or find("codex")

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "name": self.name, "installed": False, "signed_in": False, "models": [],
                               "note": "Runs on your ChatGPT plan. This chat also shows in Codex's own history."}
        b = self.bin()
        if not b:
            return out | {"fix": "Install Codex from openai.com/codex, then sign in."}
        out["installed"] = True
        code, said = quick([b, "login", "status"], self.cwd)
        out["signed_in"] = code == 0 and "not logged in" not in said.lower()
        if not out["signed_in"]:
            return out | {"fix": SIGNIN}
        try:
            models = self._req("model/list", {}, 20)["data"]
        except ProviderError as e:
            return out | {"fix": e.fix or e.message}
        out["models"] = [{"id": m["id"], "name": m.get("displayName") or m["id"], "hint": m.get("description") or "",
                          "efforts": [x["reasoningEffort"] for x in m.get("supportedReasoningEfforts") or []], "default_effort": m.get("defaultReasoningEffort")}
                         for m in models if not m.get("hidden")]
        out["default"] = next((m["id"] for m in models if m.get("isDefault")), out["models"][0]["id"] if out["models"] else None)
        return out

    # ---- the process ----
    def _start(self) -> Pipe:
        with self.lock:
            if self.pipe and self.pipe.alive:
                return self.pipe
            b = self.bin()
            if not b:
                raise ProviderError("Codex is not installed.", "Install it, or pick another provider.")
            have = {ln.split()[0] for ln in quick([b, "features", "list"], self.cwd)[1].splitlines() if ln.split()}
            off = [x for f in OFF if f in have for x in ("--disable", f)]
            servers = [x for name in self._servers() for x in ("-c", f"mcp_servers.{name}.enabled=false")]     # their own MCP servers stay out of a tutoring chat
            self.known.clear()
            hello = {"clientInfo": {"name": self.client, "title": self.client, "version": "1"}, "capabilities": {"experimentalApi": True}}
            try:
                self.pipe = pipe = Pipe([b, "app-server", *off, "-c", "agents.enabled=false", *servers], self.cwd, self._on)
                self._req("initialize", hello, 30, pipe)
            except ProviderError:                                               # a switch this version or their config does not accept: start plain
                self.pipe = pipe = Pipe([b, "app-server", "--disable", "shell_tool", "--disable", "unified_exec"], self.cwd, self._on)
                self._req("initialize", hello, 30, pipe)
            pipe.send({"method": "initialized"})
            return pipe

    @staticmethod
    def _servers() -> list[str]:
        """Names in their config.toml. Ones that plugins add are gone with `--disable plugins`."""
        try:
            conf = tomllib.loads((Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml").read_text(encoding="utf-8"))
            return [n for n in conf.get("mcp_servers") or {} if n.replace("-", "").replace("_", "").isalnum()]
        except (OSError, ValueError):
            return []

    def _on(self, m: dict[str, Any] | None) -> None:
        if m is None:
            for q in [*self.waits.values(), *self.turns.values()]:
                q.put(None)
        elif "method" not in m:
            q2 = self.waits.get(m.get("id"))                                    # type: ignore[arg-type]
            if q2:
                q2.put(m)
        else:
            q3 = self.turns.get((m.get("params") or {}).get("threadId") or "")
            if q3:
                q3.put(m)
            elif "id" in m:
                self.pipe.send({"id": m["id"], "error": {"code": -32601, "message": "Not available here."}})     # type: ignore[union-attr]

    def _req(self, method: str, params: dict[str, Any], timeout: float = 30, pipe: Pipe | None = None) -> dict[str, Any]:
        pipe = pipe or self._start()
        with self.lock:
            self.n += 1
            i, q = self.n, queue.Queue()                                        # type: ignore[var-annotated]
            self.waits[i] = q
        pipe.send({"id": i, "method": method, "params": params})
        try:
            m = q.get(timeout=timeout)
        except queue.Empty:
            raise ProviderError("Codex did not answer.", "Try again.") from None
        finally:
            self.waits.pop(i, None)
        if m is None:
            raise explain(self.name, pipe.errors, SIGNIN)
        if "error" in m:
            raise explain(self.name, str(m["error"].get("message") or m["error"]), SIGNIN)
        return m.get("result") or {}

    # ---- one message ----
    def run(self, ask: Ask, turn: Turn) -> Done:
        self._start()
        setup = {"model": ask.model, "cwd": str(self.cwd), "sandbox": "read-only", "approvalPolicy": "never", "baseInstructions": ask.system,
                 "config": {"web_search": "disabled", "project_doc_max_bytes": 0, "include_permissions_instructions": False, "include_apps_instructions": False,
                            "include_environment_context": False, "include_collaboration_mode_instructions": False, "skills": {"include_instructions": False}}}
        opened, ref = (ask.system, json.dumps(ask.tools)), ask.ref
        if ref and self.known.get(ref) != opened:
            self._req("thread/resume", setup | {"threadId": ref, "excludeTurns": True})
        elif not ref:
            tools = [{"type": "function", "name": t["name"], "description": t["description"], "inputSchema": t["schema"]} for t in ask.tools]
            ref = self._req("thread/start", setup | {"environments": [], "dynamicTools": tools})["thread"]["id"]
            if ask.title:
                self._req("thread/name/set", {"threadId": ref, "name": ask.title})
        self.known[ref] = opened
        q: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.turns[ref] = q
        try:
            text = "\n\n".join([ask.history] * bool(ask.history) + [f'<file name="{f.name}">\n{f.text}\n</file>' for f in ask.files if f.text is not None] + [ask.text])
            sent: list[dict[str, Any]] = [{"type": "localImage", "path": str(f.path)} for f in ask.files if f.text is None]
            r = self._req("turn/start", {"threadId": ref, "input": [*sent, {"type": "text", "text": text, "text_elements": []}], "model": ask.model, "summary": "detailed",
                                         **({"effort": ask.effort} if ask.effort else {})})
            self.now[ask.thread] = (ref, r["turn"]["id"])
            if turn.stopping.is_set():
                self.stop(ask.thread)
            return self._listen(ref, q, turn)
        finally:
            self.turns.pop(ref, None)
            self.now.pop(ask.thread, None)

    def _listen(self, ref: str, q: queue.Queue[dict[str, Any] | None], turn: Turn) -> Done:
        usage: dict[str, int] | None = None
        error, code = "", None
        while True:
            m = q.get()
            if m is None:
                if turn.stopping.is_set():
                    return Done("stopped", ref, usage)
                raise explain(self.name, self.pipe.errors if self.pipe else "", SIGNIN)
            method, p = m["method"], m.get("params") or {}
            item = p.get("item") or {}
            if method == "item/agentMessage/delta":
                turn.text(p["delta"])
            elif method == "item/started" and item.get("type") == "reasoning":
                turn.think()
            elif method in ("item/reasoning/summaryTextDelta", "item/reasoning/textDelta"):
                turn.think(p.get("delta") or "")
            elif method == "item/started" and item.get("type") == "dynamicToolCall":
                turn.tool_start(item["id"], item.get("tool") or "", item.get("arguments"))
            elif method == "item/tool/call" and "id" in m:
                threading.Thread(target=self._tool, args=(m["id"], p, turn), daemon=True).start()
            elif "id" in m:                                                     # an approval: the tutor has nothing that needs one
                self.pipe.send({"id": m["id"], "result": {"decision": "decline"}})                                # type: ignore[union-attr]
            elif method == "thread/tokenUsage/updated":
                last = p["tokenUsage"]["last"]
                was = usage or {"prompt": 0, "cached": 0, "output": 0}
                usage = {"prompt": was["prompt"] + last["inputTokens"], "cached": was["cached"] + last["cachedInputTokens"], "output": was["output"] + last["outputTokens"],
                         "window": p["tokenUsage"].get("modelContextWindow") or 0}
            elif method == "error" and not p.get("willRetry"):
                error, code = p["error"].get("message") or "", p["error"].get("codexErrorInfo")
            elif method == "turn/completed":
                t = p["turn"]
                if t["status"] == "interrupted":
                    return Done("stopped", ref, usage, self._command())
                if t["status"] == "failed":
                    e = t.get("error") or {}
                    error, code = e.get("message") or error, e.get("codexErrorInfo") or code
                    limit = isinstance(code, str) and ("LimitExceeded" in code or code == "sessionBudgetExceeded")
                    raise explain(self.name, ("usage limit reached. " if limit else "sign in " if code == "unauthorized" else "") + error, SIGNIN)
                return Done("done", ref, usage, self._command())

    def _tool(self, rid: Any, p: dict[str, Any], turn: Turn) -> None:
        text, failed = turn.call(p.get("tool") or "", p.get("arguments") or {}, p.get("callId"))
        if self.pipe:
            self.pipe.send({"id": rid, "result": {"success": not failed, "contentItems": [{"type": "inputText", "text": text}]}})

    def _command(self) -> str:
        return " ".join(["codex", *(self.pipe.cmd[1:] if self.pipe else [])])

    # ---- stop, close ----
    def stop(self, thread: str) -> None:
        now = self.now.get(thread)
        if now and self.pipe:
            with self.lock:
                self.n += 1
                n = self.n
            self.pipe.send({"id": n, "method": "turn/interrupt", "params": {"threadId": now[0], "turnId": now[1]}})

    def rest(self, seconds: float) -> None:
        with self.lock:
            if self.pipe and not self.turns and time.monotonic() - self.pipe.used >= seconds:
                self.pipe.close()
                self.pipe = None

    def close(self) -> None:
        self.turns.clear()
        self.rest(0)
