#!/usr/bin/env python3
"""Repository privacy and hygiene check.

Blocks forbidden data files, databases, browser profiles, home paths, and
private tokens from ever entering the public Smudge repository. Optionally
checks an external private wordlist via $SMUDGE_PRIVATE_WORDLIST.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_EXTS = {".db", ".sqlite", ".sqlite3", ".duckdb", ".wav", ".m4a", ".mp3", ".webm"}
FORBIDDEN_DIRS = {"data", "browser-profile", ".venv"}
FORBIDDEN_NAMES = {"secrets.json", "student.json", ".env"}

# Catch hardcoded personal home directories or private tailscale URLs.
FORBIDDEN_PATTERNS = [
    re.compile(r"/Users/[A-Za-z0-9._-]+/"),
    re.compile(r"/home/[A-Za-z0-9._-]+/"),
    re.compile(r"C:\\\\Users\\\\[A-Za-z0-9._-]+\\\\"),
    re.compile(r"\.ts\.net\b", re.I),
]

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "dist", "build", "node_modules"}


def files_of(root: Path) -> list[Path]:
    """What git has or would add. A virtual environment or a build folder it ignores is not in the repo. Without git, everything."""
    try:
        got = subprocess.run(["git", "-C", str(root), "ls-files", "-coz", "--exclude-standard"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return list(root.rglob("*"))
    files = {root / name for name in got.decode("utf-8").split("\0") if name}
    return sorted(files | {up for f in files for up in f.parents if root in up.parents})


def scan_repo(root: Path = ROOT, extra_words: list[str] | None = None) -> list[str]:
    issues: list[str] = []
    words = [w.strip().lower() for w in (extra_words or []) if w.strip()]

    wl_env = os.environ.get("SMUDGE_PRIVATE_WORDLIST")
    if wl_env and Path(wl_env).is_file():
        for line in Path(wl_env).read_text(encoding="utf-8").splitlines():
            w = line.strip().lower()
            if w and not w.startswith("#"):
                words.append(w)

    for path in files_of(root):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue

        if path.is_dir() and path.name in FORBIDDEN_DIRS and rel.parts[0] != "src":
            issues.append(f"Forbidden directory in repo: {rel}")
            continue

        if not path.is_file():
            continue

        if path.name in FORBIDDEN_NAMES:
            issues.append(f"Forbidden secret/student file in repo: {rel}")
        if path.suffix.lower() in FORBIDDEN_EXTS:
            issues.append(f"Forbidden binary/database file in repo: {rel}")

        # Scan text files
        if path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        for pat in FORBIDDEN_PATTERNS:
            if pat.search(text):
                issues.append(f"Forbidden path/host pattern {pat.pattern!r} in {rel}")

        low = text.lower()
        for w in words:
            if w in low:
                issues.append(f"Private wordlist token matched in {rel}")

    return issues


def main() -> int:
    issues = scan_repo()
    if issues:
        print("LEAK CHECK FAILED:")
        for item in issues:
            print("  -", item)
        return 1
    print("OK: zero personal data, databases, or forbidden paths found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
