"""Ask one model one question sheet and get JSON back: `ask("codex:gpt-6.2-sol:medium", system, prompt, schema)`.

Each runs the maintainer's own signed-in command line tool with a clean environment, an empty folder, no tools, no memory files and
no saved session where the tool allows it. A solver is written company:model:effort. The company is the tool: claude, codex or agy.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

COMPANY = {"claude": "Anthropic", "codex": "OpenAI", "agy": "Google"}
CODEX_OFF = ("shell_tool", "unified_exec", "apps", "plugins", "multi_agent", "hooks")
CODEX_STOP = 85  # percent of the ChatGPT plan's 5-hour or weekly allowance. Past 100, codex silently spends the account's paid credits
AGY_DENY = ("command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)")


class SolverError(RuntimeError):
    pass


def name_of(solver: str) -> str:
    """codex:gpt-6.2-sol:medium -> GPT-6.2 Sol, claude:claude-sonnet-5-5 -> Claude Sonnet 5.5. The name a student reads."""
    tool, _, rest = solver.partition(":")
    model = re.sub(r"-(low|medium|high|xhigh|\d{8})$", "", rest.partition(":")[0])
    model = re.sub(r"(?<=\d)-(?=\d)", ".", model)
    if tool == "claude" and not model.startswith("claude"):
        model = f"claude-{model}"
    return re.sub(r"^Gpt ", "GPT-", " ".join(w.capitalize() for w in model.split("-")))


def _env() -> dict[str, str]:
    keep = ("HOME", "PATH", "USER", "LOGNAME", "TMPDIR", "LANG", "SHELL")
    return {k: os.environ[k] for k in keep if k in os.environ} | {"NO_COLOR": "1"}


def _run(cmd: list[str], text: str, cwd: str, timeout: int) -> str:
    try:
        p = subprocess.run(cmd, input=text, capture_output=True, text=True, cwd=cwd, env=_env(), timeout=timeout)
    except FileNotFoundError as exc:
        raise SolverError(f"{cmd[0]} is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise SolverError(f"{cmd[0]} took longer than {timeout} seconds") from exc
    if p.returncode:
        raise SolverError(f"{cmd[0]} stopped with code {p.returncode}: {(p.stderr.strip() or p.stdout.strip() or 'no message').splitlines()[0][:300]}")
    return p.stdout


def _json(text: str) -> Any:
    """The JSON object in a reply, with or without a code fence round it."""
    try:
        return json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise SolverError(f"no JSON in the reply: {text[:200]!r}") from None
        try:
            return json.loads(m.group())
        except ValueError as exc:
            raise SolverError(f"broken JSON in the reply: {exc}") from None


def _claude(model: str, effort: str, system: str, prompt: str, schema: dict, cwd: str, timeout: int) -> tuple[Any, int, str]:
    out = json.loads(_run(
        ["claude", "-p", "--output-format", "json", "--model", model, *(["--effort", effort] if effort else []), "--system-prompt", system,
         "--json-schema", json.dumps(schema), "--tools", "", "--no-chrome", "--strict-mcp-config", "--setting-sources", "",
         "--disable-slash-commands", "--no-session-persistence"], prompt, cwd, timeout))
    if out.get("is_error"):
        raise SolverError(f"claude: {str(out.get('result'))[:300]}")
    u = out.get("usage") or {}
    return out.get("structured_output") or _json(out.get("result") or ""), sum(v for k, v in u.items() if k.endswith("tokens") and isinstance(v, int)), next(iter(out.get("modelUsage") or {}), model)


def _codex_plan() -> int:
    """The larger percent used of the plan's two windows, asked of codex's own server. No model is called."""
    p = subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=_env())
    late = threading.Timer(25, p.kill)
    late.start()
    try:
        for m in ({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "gate", "version": "1"}}}, {"method": "initialized"}, {"id": 2, "method": "account/rateLimits/read"}):
            p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
        for line in p.stdout:
            if (m := json.loads(line)).get("id") == 2:
                got = m["result"]["rateLimits"]
                return max(int(got[k]["usedPercent"]) for k in ("primary", "secondary") if got.get(k))
        raise ValueError("no answer")
    finally:
        late.cancel()
        p.kill()
        p.wait()


_plan: dict[str, float] = {}
_plan_lock = threading.Lock()


def _codex_may_run() -> None:
    """Raises when the plan is nearly used up or can't be read, so a check never spends credits. Read again after 30 seconds."""
    with _plan_lock:
        if time.time() - _plan.get("at", 0) > 30:
            try:
                used = _codex_plan()
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise SolverError(f"codex: the plan's allowance can't be read, so nothing was asked ({exc})") from exc
            _plan.update(at=time.time(), used=used)
        if _plan["used"] >= CODEX_STOP:
            raise SolverError(f"codex: {_plan['used']}% of the plan's allowance is used, so nothing was asked. Past 100% it spends paid credits")


def _codex(model: str, effort: str, system: str, prompt: str, schema: dict, cwd: str, timeout: int) -> tuple[Any, int, str]:
    _codex_may_run()
    Path(cwd, "schema.json").write_text(json.dumps(schema))
    Path(cwd, "system.md").write_text(system)
    out = _run(
        ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "-s", "read-only", "-m", model,
         *(["-c", f'model_reasoning_effort="{effort}"'] if effort else []), "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0", "-c", 'model_instructions_file="system.md"',
         *(x for f in CODEX_OFF for x in ("--disable", f)), "--output-schema", "schema.json", "-"], prompt, cwd, timeout)
    text, used = "", 0
    for line in out.splitlines():
        if not line.startswith("{"):
            continue
        e = json.loads(line)
        item = e.get("item") or {}
        if item.get("type") == "agent_message":
            text = item.get("text") or text
        if e.get("type") in ("error", "turn.failed"):
            raise SolverError(f"codex: {json.dumps(e)[:300]}")
        if e.get("type") == "turn.completed":
            used = (e["usage"].get("input_tokens") or 0) + (e["usage"].get("output_tokens") or 0)
    return _json(text), used, model


def _agy(model: str, effort: str, system: str, prompt: str, schema: dict, cwd: str, timeout: int) -> tuple[Any, int, str]:
    agents = Path(cwd, ".agents", "agents")
    agents.mkdir(parents=True)
    (agents / "solver.md").write_text(f"---\nname: solver\ndescription: Solves questions\nmainAgent: true\nsubagent: false\nexcludeDefaultComponents: true\ntools: []\n---\n{system}\n")
    settings = {"agentMode": "", "toolPermission": "request-review", "allowNonWorkspaceAccess": False, "enableTerminalSandbox": True,
                "disableSlashCommands": True, "permissions": {"allow": [], "deny": [*AGY_DENY, "mcp(*)"]}}
    Path(cwd, "settings.json").write_text(json.dumps(settings))
    prompt += f"\n\nReply with one JSON object that fits this schema and nothing else:\n{json.dumps(schema)}"  # its own schema flag needs a tool we took away
    out = json.loads(_run(
        ["agy", "--output-format", "json", "--model", model, *(["--effort", effort] if effort else []), "--agent", "solver", "--sandbox",
         "--disable-slash-commands", "--settings", "settings.json", f"-p={prompt}"], "", cwd, timeout))
    if out.get("status") != "SUCCESS":
        raise SolverError(f"agy: {json.dumps(out)[:300]}")
    with contextlib.suppress(subprocess.TimeoutExpired):  # it always saves the conversation: remove ours
        subprocess.run(["agy", "conversations", "clean", "--yes", str(out["conversation_id"])], capture_output=True, env=_env(), timeout=60)
    return _json(out.get("response") or ""), (out.get("usage") or {}).get("total_tokens") or 0, model


def ask(solver: str, system: str, prompt: str, schema: dict, timeout: int = 900) -> dict[str, Any]:
    """{reply, tokens, seconds, name}. Raises SolverError with a plain reason."""
    tool, model, effort = (solver.split(":") + ["", ""])[:3]
    run = {"claude": _claude, "codex": _codex, "agy": _agy}.get(tool)
    if not run or not model:
        raise SolverError(f"write a solver as company:model:effort, with claude, codex or agy first. Got {solver!r}")
    t = time.time()
    with tempfile.TemporaryDirectory(prefix="gate-") as cwd:
        try:
            reply, tokens, exact = run(model, effort, system, prompt, schema, cwd, timeout)
        except (ValueError, KeyError) as exc:
            raise SolverError(f"{tool} replied in a shape this does not know: {exc}") from exc
    return {"reply": reply, "tokens": tokens, "seconds": round(time.time() - t), "name": name_of(f"{tool}:{exact}")}
