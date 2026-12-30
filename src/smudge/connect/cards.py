"""The card other apps draw in a chat (MCP Apps): one HTML file with everything inside, built from web/card. It asks for no network."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from smudge import __version__, brand

FILE = Path(__file__).resolve().parent / "card.html"
URI = f"ui://{brand.SLUG}/card-{__version__}.html"          # the version is in the address because apps keep a copy
MIME = "text/html;profile=mcp-app"


def about() -> dict[str, Any]:
    return {"uri": URI, "name": "card", "title": f"{brand.NAME} card", "mimeType": MIME}


def read(uri: str) -> dict[str, Any] | None:
    if not uri.startswith(f"ui://{brand.SLUG}/card"):
        return None
    return {"uri": uri, "mimeType": MIME, "text": FILE.read_text(encoding="utf-8"), "_meta": {"ui": {"prefersBorder": True}}}
