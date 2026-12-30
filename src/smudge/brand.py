"""The product name, in one place. The web app imports the same brand.json. `python3 tools/rename.py "New Name"` changes it everywhere."""
from __future__ import annotations

import json
from pathlib import Path

_B = json.loads((Path(__file__).resolve().parent / "brand.json").read_text(encoding="utf-8"))

NAME: str = _B["name"]
SLUG: str = _B["slug"]
TAGLINE: str = _B["tagline"]
REPO: str = _B["repo"]
HOME_ENV = f"{SLUG.upper()}_HOME"      # overrides where records are kept
HOME_DIR = f".{SLUG}"                  # under the home folder by default
WAS: list[str] = _B.get("was") or []   # earlier names, newest first: records kept under one of them are opened where they are


def records(folder: Path) -> Path:
    """The record in this folder. One made under an earlier name is used as it is, so nothing is moved or copied."""
    new = folder / f"{SLUG}.db"
    return new if new.exists() else next((p for w in WAS if (p := folder / f"{w}.db").exists()), new)
