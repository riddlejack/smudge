"""The apps we can be used inside: is it on this computer, is it set up, when did it last ask for something, and the exact steps.

We only ever look for our own name in an app's settings, and never change them. The student runs the step.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

from smudge import brand
from smudge.connect import bundle

HOME = Path.home()


def _find(name: str, *places: str) -> str | None:
    return next(filter(None, map(shutil.which, (name, *(str(Path(p).expanduser()) for p in places)))), None)           # which, because on Windows it is uv.exe


def _app(*names: str) -> bool:
    roots = [Path("/Applications"), HOME / "Applications"] if sys.platform == "darwin" else \
        [Path(os.environ[v]) for v in ("LOCALAPPDATA", "PROGRAMFILES") if v in os.environ]
    return any((r / n).exists() for r in roots for n in names)


def _read(p: Path, load: Any) -> dict[str, Any]:
    try:
        v = load(p.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _claude_code() -> bool:
    d = os.environ.get("CLAUDE_CONFIG_DIR")
    servers = _read(Path(d) / ".claude.json" if d else HOME / ".claude.json", json.loads).get("mcpServers") or {}
    plugins = _read((Path(d) if d else HOME / ".claude") / "settings.json", json.loads).get("enabledPlugins") or {}
    return brand.SLUG in servers or _plugin(plugins)


def _codex() -> bool:
    c = _read(Path(os.environ.get("CODEX_HOME") or HOME / ".codex") / "config.toml", tomllib.loads)
    return brand.SLUG in (c.get("mcp_servers") or {}) or _plugin(c.get("plugins") or {})


def _antigravity() -> bool:
    d = HOME / ".gemini" / "config"
    return brand.SLUG in (_read(d / "mcp_config.json", json.loads).get("mcpServers") or {}) or (d / "plugins" / brand.SLUG / "plugin.json").is_file()


def _plugin(on: dict[str, Any]) -> bool:
    return any(k.split("@")[0] == brand.SLUG and (v.get("enabled", True) if isinstance(v, dict) else v) for k, v in on.items())


def _claude_app() -> bool:
    d = HOME / "Library/Application Support/Claude" if sys.platform == "darwin" else Path(os.environ.get("APPDATA") or HOME / ".config") / "Claude"
    ext = d / "Claude Extensions"
    try:
        return any(brand.SLUG in f.name.lower() for f in ext.iterdir()) if ext.is_dir() else False
    except OSError:
        return False


def start_command(store: Any) -> list[str]:
    """How another app starts us. A full path, because apps opened from the dock do not see the terminal's PATH."""
    script = str(bundle.refresh(store, create=True))
    uv = _find("uv", "~/.local/bin/uv", "/opt/homebrew/bin/uv", "/usr/local/bin/uv", "~/.cargo/bin/uv")
    python = sys.executable if sys.platform == "win32" else getattr(sys, "_base_executable", None) or sys.executable    # on Windows the one with the time zones
    return [uv, "run", "--script", script] if uv else [python, script]


def shell(words: list[str]) -> str:
    """To paste in a terminal. PowerShell keeps a bare -- for itself when the program is a script, as npm's are."""
    return " ".join('"--"' if w == "--" else subprocess.list2cmdline([w]) for w in words) if sys.platform == "win32" else shlex.join(words)


def _used(store: Any) -> dict[str, str]:
    with store.connect() as con:
        return {r["id"]: r["last_at"] for r in con.execute("SELECT id, last_at FROM mcp_clients")}


def clients(store: Any) -> list[dict[str, Any]]:
    run, used = start_command(store), _used(store)
    n = brand.SLUG
    codex_cli = _find("codex", "/opt/homebrew/bin/codex", "~/.local/bin/codex")
    agy = _find("agy", "~/.local/bin/agy", "/opt/homebrew/bin/agy")
    inside = "Practice, answers and what you learn are saved here."
    rows = [
        ("claude-code", "Claude Code", bool(_find("claude", "~/.local/bin/claude", "/opt/homebrew/bin/claude")), _claude_code(), [
            {"text": "Run this once in a terminal.", "command": shell(["claude", "mcp", "add", "--scope", "user", n, "--", *run])},
            {"text": "Open Claude Code and type: quiz me."}], inside),
        ("codex", "Codex", bool(codex_cli), _codex(), [
            {"text": "Run this once in a terminal.", "command": shell(["codex", "mcp", "add", n, "--", *run])},
            {"text": "Open Codex and type: quiz me."}], inside),
        ("claude-desktop", "Claude app", _app("Claude.app", "AnthropicClaude", "Claude"), _claude_app(), [
            {"text": "Open this file. Claude asks to install it.", "file": "/api/connect/claude-desktop/file"},
            {"text": "In a new chat, type: quiz me."}], "On this computer only, not on your phone or claude.ai. Your chat stays in Claude."),
        ("chatgpt", "ChatGPT app", _app("ChatGPT.app", "Programs/ChatGPT"), _codex() and _app("ChatGPT.app", "Programs/ChatGPT"), [
            {"text": "In the ChatGPT desktop app, open Settings, MCP servers, Add server, and choose STDIO."},
            {"text": f"Name it {n}. Paste this as the command, then restart ChatGPT.", "command": shell(run)}], "On this computer only, not on chatgpt.com or your phone."),
        ("antigravity", "Gemini, in Antigravity", bool(agy) or _app("Antigravity.app", "Programs/Antigravity"), _antigravity(), [
            {"text": "Run this once in a terminal.", "command": shell(["agy", "mcp", "add", n, "--", *run])} if agy else
            {"text": "Paste this in a new chat in Antigravity.", "command": ask()},
            {"text": "Quit Antigravity, open it again and type: quiz me."}], "On this computer only, not on gemini.google.com or your phone."),
    ]
    return [{"id": i, "name": name, "installed": on, "connected": bool(set_up), "last_used_at": used.get(i), "steps": steps, "note": note}
            for i, name, on, set_up, steps, note in rows]


def ask() -> str:
    raw = brand.REPO.replace("https://github.com/", "https://raw.githubusercontent.com/")
    return f"Set up {brand.NAME} for me. Read {raw}/main/skills/set-up/SKILL.md and follow it."
