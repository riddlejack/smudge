"""All HTTP routes. One module per area, one owner per module (docs/OWNERS.md). The contract is docs/API.md.

`python -m smudge.api` lists what is not built yet.
"""
from __future__ import annotations

from smudge.api import chat, connect, exams, imports, mine, notes, practice, progress, review, sets, sources, state, today, ways, words
from smudge.api.http import Route

MODULES = (state, today, practice, sets, review, progress, words, notes, imports, sources, connect, chat, exams, ways, mine)


def all_routes() -> list[Route]:
    # Fixed paths before ones with a :name, so /api/words/next is never read as /api/words/:id.
    return sorted((r for m in MODULES for r in m.routes.all), key=lambda r: r.pattern.count(":"))
