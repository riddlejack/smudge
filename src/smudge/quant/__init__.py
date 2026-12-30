"""Maths questions made by code. The key is worked out exactly by two methods, and each wrong answer comes from a named mistake.

    make("gre", "quant.algebra", 10, avoid={"t:gre-both-roots", ...})   # new ideas only
    make("gre", "quant.algebra", 5, avoid={item ids already met})       # new numbers in ideas already met
    make("gre", "", 1, avoid={item ids already met}, like=item)         # one like this

`python -m smudge.quant` writes the starter packs and prints questions to read.
"""
from __future__ import annotations

import json
from functools import cache
from random import Random, SystemRandom
from typing import Any

from smudge.exams import load_exam
from smudge.quant.kit import TEMPLATES, KeyMismatch, Template, build
from smudge.quant import act, act_data, act_more, gmat, gmat_di, gre, gre_more, hard, hard_more, sat, sat_core, sat_data, sat_geo, sat_more  # noqa: F401  (each file registers its templates)

__all__ = ["KeyMismatch", "available", "build", "make", "templates"]
_FIRST = 10_000  # seeds below this belong to the shipped packs


def has(exam: str) -> bool:
    """Are there templates for this exam at all? An exam someone added has none, and is not in our folder either."""
    return any(t.exam == exam for t in TEMPLATES.values())


def templates(exam: str, scope: str = "") -> list[Template]:
    """The templates in a topic: a section, a type, or type.subtype. Unknown exams and topics raise."""
    pack = load_exam(exam)
    known = {s["id"] for s in pack.sections} | set(pack.type_by_id) | {f"{t['id']}.{s['id']}" for t in pack.types for s in t.get("subtypes") or []}
    if scope and scope not in known:
        raise ValueError(f"unknown topic {scope!r} for {exam}")
    return [t for t in TEMPLATES.values() if t.exam == exam and (not scope or f"{t.type}.{t.subtype}.".startswith(scope + "."))]


def available(exam: str, scope: str = "", avoid: set[str] | frozenset[str] = frozenset()) -> int:
    """How many ideas in this topic the student has not met."""
    return sum(t.family not in avoid for t in templates(exam, scope))


@cache
def _shipped(exam: str) -> frozenset[str]:
    from smudge.bank import BANK_DIR
    return frozenset(i["id"] for f in sorted((BANK_DIR / exam).glob("quant-*.json")) for i in json.loads(f.read_text(encoding="utf-8"))["items"])


def make(exam: str, scope: str, n: int, avoid: set[str] | frozenset[str] = frozenset(), like: dict[str, Any] | None = None,
         rng: Random | None = None) -> list[dict[str, Any]]:
    """Up to `n` finished items with origin `generated`. `avoid` holds families, item ids, or both; nothing in it comes back.

    Each item is a different idea while there are ideas left in reach, spread across subtopics. Fewer than `n` means the topic
    has run out: it never repeats to fill up. An id comes from the numbers in the question, so passing the ids a student has met
    is enough to never show the same numbers twice.
    """
    rng = rng or SystemRandom()
    pool = [t for t in templates(exam, "" if like else scope)]
    if like:
        own = [t for t in pool if t.family == like.get("family")]
        near = [t for t in pool if t.type == like.get("type") and t.family not in avoid]
        pool = own or [t for t in near if t.subtype == like.get("subtype")] or near
        avoid = {a for a in avoid if a != like.get("family")} | {str(like.get("id"))}
    pool = [t for t in pool if t.family not in avoid]
    rng.shuffle(pool)
    if like:
        pool.sort(key=lambda t: abs(t.difficulty - (like.get("difficulty") or t.difficulty)))
    met, out, taken = set(avoid) | _shipped(exam), [], dict.fromkeys((t.id for t in pool), 0)
    subs: dict[str, int] = {}
    while pool and len(out) < n:
        # Least used idea first, then least used subtopic. sort is stable, so ties stay shuffled.
        t = min(pool, key=lambda t: (taken[t.id], subs.get(f"{t.type}.{t.subtype}", 0)))
        item = _fresh(t, met, rng)
        if item is None:
            pool.remove(t)
            continue
        met.add(item["id"])
        out.append(item)
        taken[t.id] += 1
        subs[f"{t.type}.{t.subtype}"] = subs.get(f"{t.type}.{t.subtype}", 0) + 1
    return out


def _fresh(t: Template, met: set[str], rng: Random) -> dict[str, Any] | None:
    for _ in range(400):
        item = build(t, rng.randrange(_FIRST, 2**40))
        if item and item["id"] not in met:
            return item
    return None
