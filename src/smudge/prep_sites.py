"""The prep sites we have looked at: what each lets a student take out, what its terms say, and the ways in that respect them.

data/sites.json holds the facts, with a link and a date for each. docs/SITES.md is written from it: `python tools/sites/doc.py`.
A way that a site's terms rule out is not in its `ways`, and the page and the server both go by that list. The one exception is the extension: where
the terms forbid it, `why` says so and what it could cost, and the student decides.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

FILE = Path(__file__).resolve().parent / "data" / "sites.json"
WAYS = ("file", "paste", "shots", "extension", "type")


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    return json.loads(FILE.read_text(encoding="utf-8"))


def by_name(name: str) -> dict[str, Any] | None:
    k = (name or "").strip().lower()
    return next((s for s in load()["sites"] if k and k in (s["id"], s["name"].lower())), None)


def allows(name: str, way: str) -> bool:
    """A site we have not looked at is up to the student, except the extension, which only runs where the terms were read."""
    s = by_name(name)
    return way in s["ways"] if s else way != "extension"


def by_url(url: str) -> dict[str, Any] | None:
    try:
        host = (urlsplit(url).hostname or "").removeprefix("www.")
    except ValueError:
        return None
    for s in load()["sites"]:
        own = (urlsplit(s["url"]).hostname or "").removeprefix("www.")
        if host == own or host.endswith("." + own):
            return s
    return None


def for_exam(exam: str | None) -> list[dict[str, Any]]:
    """What the page needs. `cfa` covers cfa-1, cfa-level-2 and so on."""
    def fits(s: dict[str, Any]) -> bool:
        return any(exam == e or str(exam).startswith(e + "-") for e in s["exams"])
    return [{k: s[k] for k in ("id", "name", "url", "ways", "why", "steps", "comes", "missing", "tried")} | {"terms_url": next((t["url"] for t in s["terms"] if t["url"]), None)} for s in load()["sites"] if fits(s)]
