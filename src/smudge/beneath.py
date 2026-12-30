"""Going back a step: when a maths topic keeps going wrong, the topic it rests on may be what is missing.

`rests.json` beside an exam says which kind rests on which, and the two school standards each link comes from (Achieve the Core's Coherence Map). A link is a
likely cause, never proof, so this only ever offers. It takes three misses in the last five tries: someone who gets 80% right sees that about 6 times in 100.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

LAST, MISSES = 5, 3                 # look at the last five; three wrong is a pattern, one or two may be slips
SOLID = .75                         # the topic underneath is fine once this share of its last five is right
SLIPS = ("ARITHMETIC_SLIP", "ALGEBRA_SIGN", "RUSHED", "TIME_SINK")       # they said why, and it was not the topic


@lru_cache(maxsize=16)
def rests(exam: str) -> dict[str, list[dict[str, str]]]:
    f = Path(__file__).parent / "data" / "exams" / exam / "rests.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


def offer(rec: Any, bank: Any = None, only: set[str] | None = None) -> dict[str, Any] | None:
    """The one step back worth most, or None. `only`: the kinds just practised, for the end of a set."""
    links = rests(rec.pack.id)
    if not links:
        return None
    slips = {r[0] for r in rec.con.execute(f"SELECT answer_id FROM reviews WHERE cause IN ({','.join('?' * len(SLIPS))})", SLIPS)}
    tries: dict[str, list[tuple[Any, bool]]] = {}
    for r in sorted(rec.dated, key=lambda r: r["answered_at"]):
        if r["subtype"] and r["first_sight"] and not r["aided"] and r["id"] not in slips and (r["correct"] or (r["difficulty"] or 2) < 4):     # missing the hardest ones says little
            tries.setdefault(f"{r['qtype']}.{r['subtype']}", []).append((r["answered_at"], r["correct"] or bool(r.get("clock_miss"))))
    last = {s: v[-LAST:] for s, v in tries.items()}

    def shaky(s: str) -> bool:
        return sum(not ok for _, ok in last.get(s, [])) >= MISSES

    def base(s: str, seen: tuple[str, ...] = ()) -> str | None:
        """The topic to go back to: one step, and further only while that one is going wrong too."""
        for x in links.get(s, []):
            on = x["on"]
            got = last.get(on, [])
            if on in seen or len(got) >= MISSES and sum(ok for _, ok in got) / len(got) >= SOLID:
                continue
            return (shaky(on) and base(on, (*seen, s))) or on
        return None

    best: tuple[float, dict[str, Any]] | None = None
    for s in links:
        if not shaky(s) or only is not None and s not in only or not (on := base(s)) or bank and not bank.count(on):
            continue
        missed = sum(not ok for _, ok in last[s])
        rank = missed / len(last[s]) * (rec.stakes.get(s.rpartition(".")[0]) or .01)
        if not best or rank > best[0]:
            best = rank, {"scope": on, "name": rec.names(on), "over": s, "over_name": rec.names(s), "missed": missed, "tried": len(last[s]), "n": min(5, bank.count(on)) if bank else 5}
    return best and best[1]
