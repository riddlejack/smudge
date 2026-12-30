"""The person's own skills: folders with a SKILL.md. Off until they turn one on for a chat. Nothing in them is run."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

PLACES = (".claude/skills", ".agents/skills", ".codex/skills", ".gemini/skills")
MAX_TEXT = 40_000


def _find(home: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for place in PLACES:
        root = home / place
        if root.is_dir():
            for f in sorted(root.glob("*/SKILL.md")):
                out.setdefault(f.parent.name, f)
    return out


def _head(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not m:
        return {}, text
    head, key = {}, ""
    for line in m[1].splitlines():
        kv = re.match(r"([\w-]+):\s*(.*)", line)
        if kv:
            key = kv[1]
            head[key] = "" if kv[2] in (">", "|", ">-", "|-") else kv[2].strip("\"'")
        elif key and line.startswith((" ", "\t")):
            head[key] = f"{head[key]} {line.strip()}".strip()
    return head, text[m.end():]


def listing(home: Path | None = None) -> list[dict[str, Any]]:
    out = []
    for sid, f in _find(home or Path.home()).items():
        try:
            head, _ = _head(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        out.append({"id": sid, "name": head.get("name") or sid, "description": head.get("description", "")[:300]})
    return sorted(out, key=lambda s: s["name"].lower())


def read(sid: str, file: str | None = None, home: Path | None = None) -> str | None:
    """A skill's instructions, or one of its other text files."""
    f = _find(home or Path.home()).get(sid)
    if not f:
        return None
    root = f.parent.resolve()
    target = (root / file).resolve() if file else f
    if file and root not in target.parents:
        return None
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if not file:
        text = _head(text)[1].strip()
        others = [str(p.relative_to(root)) for p in sorted(root.rglob("*.md")) if p.name != "SKILL.md"][:20]
        if others:
            text += f"\n\nOther files, opened with read(\"skill:{sid}/<file>\"): {', '.join(others)}"
    return text[:MAX_TEXT]
