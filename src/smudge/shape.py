"""Dealing a timed section with the shape of the real one: how many passages, how long each, what comes first.

The shape is data: `shape` on a block and `full_test` in exam.json (docs/EXAMS.md). A passage comes with every question it has or not at all, and never when one of its questions
has been met. When what is left cannot fill a real section, the fill is shorter and `full` is false. It is never padded with part of a passage.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict
from typing import Any, Iterable

from smudge.deal import Bank, Q
from smudge.exams import ExamPack

Unit = list[Q]          # one question alone, or a passage with all of its questions in the passage's own order


def units(bank: Bank, section: str) -> list[Unit]:
    """Everything a timed section may use now, in the bank's order."""
    whole: dict[str, Unit] = defaultdict(list)
    for q in bank.questions:
        if q.section == section:
            whole[q.passage or q.family].append(q)
    out: list[Unit] = []
    taken: set[str] = set()                                                     # one idea may be in two places. It is dealt once
    for group in sorted(whole.values(), key=lambda g: not g[0].passage):
        group.sort(key=lambda q: q.row)
        if not group[0].passage:
            group = [q for q in group if bank.fits(q, "test")][:1]              # copies of one idea: any one of them
        elif group[0].passage in bank.cut or not all(bank.fits(q, "test") for q in group) or len({q.family for q in group}) < len(group):
            continue
        if group and not taken & {q.family for q in group}:
            out.append(group)
            taken |= {q.family for q in group}
    return out


def parts_of(block: dict[str, Any]) -> list[dict[str, Any]]:
    """What a block is made of. Without a shape: anything the bank has, passages whole."""
    if not block.get("shape"):
        return [{"name": block["name"], "form": bool(block.get("form"))}]
    return block["shape"]["parts"]


def belongs(u: Unit, p: dict[str, Any], near: bool = False) -> bool:
    lo, hi = near and p.get("near") or p.get("each") or (1, 999)
    q = u[0]
    return (p.get("form") in (None, q.format == "form") and lo <= len(u) <= hi and (not p.get("kinds") or q.kind in p["kinds"]) and (not p.get("formats") or q.format in p["formats"])
            and q.format not in p.get("not_formats", ()) and q.kind not in p.get("not_kinds", ()) and (not p.get("genres") or q.genre in p["genres"]) and (not p.get("types") or all(x.type in p["types"] for x in u)) and ("sets" not in p or bool(q.passage)))


def _mixed(singles: list[Unit], k: int, weight: dict[str, float], rnd: random.Random) -> list[Unit]:
    """k questions in the test's own mix of types: each type gets its share, and chance only decides the odd one."""
    have: dict[str, list[Unit]] = defaultdict(list)
    for u in singles:
        have[u[0].type].append(u)
    for us in have.values():
        rnd.shuffle(us)
    out: list[Unit] = []
    while len(out) < k and have:
        want, total = k - len(out), sum(weight.get(t, 1.0) for t in have)
        at, mark = rnd.random(), 0.0
        for t in sorted(have, key=lambda _: rnd.random()):
            mark, start = mark + want * weight.get(t, 1.0) / total, mark
            n = sum(start <= at + j < mark for j in range(want))
            out += have[t][:n]
            have[t] = have[t][n:]
        have = {t: us for t, us in have.items() if us}
    return out[:k]


def _ways(us: list[Unit], p: dict[str, Any], n: int, weight: dict[str, float], rnd: random.Random, short: bool) -> dict[tuple[int, int], list[Unit]]:
    """(questions, passages) -> units that add up to exactly that many, within what the part allows. `short` lets it have too few, never too many."""
    lo, hi = p.get("questions") or (0, n)
    few, many = p.get("sets") or (0, n)
    if short:
        lo = few = 0
    us = rnd.sample(us, len(us))
    if all(len(u) == 1 for u in us):
        top = min(hi, many, len(us), n)
        return {(k, sum(bool(u[0].passage) for u in got)): got for k in range(max(lo, few), top + 1) for got in [_mixed(us, k, weight, rnd)]}
    found: dict[tuple[int, int], list[Unit]] = {(0, 0): []}
    for u in us:
        for (c, t), got in list(found.items()):
            key = (c + 1, t + len(u))
            if key[0] <= many and key[1] <= min(hi, n) and key not in found:
                found[key] = [*got, u]
    return {(t, sum(bool(u[0].passage) for u in got)): got for (c, t), got in found.items() if c >= few and t >= lo}


def fill(bank: Bank, section: str, block: dict[str, Any], seed: str, pool: Iterable[Unit] | None = None) -> tuple[list[Q], bool]:
    """(the questions of one real section, whether it is a full one). Not enough left for a full one: as many as fit, first in passages of the real length.
    Only when that is under half a section do passages a little longer or shorter than the real ones (`near`) come in."""
    left = list(units(bank, section) if pool is None else pool)
    got = _solve(bank, block, seed, left, short=False)
    if got is None and (block.get("shape") or {}).get("sets"):              # the right passages, one question over or under: closer to the real one than a passage fewer
        got = next((g for k in (1, -1) if (g := _solve(bank, block | {"questions": block["questions"] + k}, seed, left, short=False))), None)
    if got is None:
        got = _solve(bank, block, seed, left, short=True) or []
        if any(p.get("near") for p in parts_of(block)) and sum(len(u) for part in got for u in part) * 2 < block["questions"]:
            got = max(got, _solve(bank, block, seed, left, short=True, near=True) or [], key=lambda g: sum(len(u) for part in g for u in part))
        return _ordered(bank, got, block, random.Random(seed)), False
    return _ordered(bank, got, block, random.Random(seed)), True


def usable(bank: Bank, section: dict[str, Any], near: bool = False) -> set[str]:
    """The ideas a section on the clock could take now."""
    ps = [p for b in section["blocks"] for p in parts_of(b)]
    return {q.family for u in units(bank, section["id"]) if any(belongs(u, p, near) for p in ps) for q in u}


def _solve(bank: Bank, block: dict[str, Any], seed: str, left: list[Unit], short: bool, near: bool = False) -> list[list[Unit]] | None:
    """The units for each part, adding up to the block. `short`: the most that fits, under what a real one holds."""
    rnd, n = random.Random(seed), block["questions"]
    weight = {t["id"]: float(t["test_weight"]) for t in bank.pack.types}
    few, many = (block.get("shape") or {}).get("sets") or (0, n)
    sums: dict[tuple[int, int], list[list[Unit]]] = {(0, 0): []}
    for p in parts_of(block):
        us = [u for u in left if belongs(u, p, near)]
        left = [u for u in left if not belongs(u, p, near)]
        ways, new = list(_ways(us, p, n, weight, rnd, short).items()), {}
        for (t, c), got in sums.items():
            for (dt, dc), w in rnd.sample(ways, len(ways)):
                if t + dt <= n and c + dc <= many:
                    new.setdefault((t + dt, c + dc), [*got, w])
        sums = new
    ends = sorted(k for k in sums if short or k[0] == n and k[1] >= few)
    return sums[rnd.choice([k for k in ends if k[0] == ends[-1][0]])] if ends else None


def some(bank: Bank, us: list[Unit], n: int, seed: str) -> list[Q]:
    """About n of these on the clock, passages whole: n exactly when they add up to it, else the most under it, else the shortest passage."""
    got, _ = fill(bank, "", {"name": "", "questions": n, "shape": {"parts": [{"name": ""}]}}, seed, us)
    return got or list(min(us, key=len, default=[]))


def _ordered(bank: Bank, got: list[list[Unit]], block: dict[str, Any], rnd: random.Random) -> list[Q]:
    """`easy_first`: across the section. `listed`: the parts one after another. `first`: the first part, then no order. `blocks`: each part in one run, passages anywhere between. Else no order."""
    order, parts = (block.get("shape") or {}).get("order", "mixed"), parts_of(block)
    easy = lambda us: sorted(us, key=lambda u: sum(q.difficulty for q in u) / len(u))  # noqa: E731
    if order == "easy_first":
        us = easy(rnd.sample(all_ := [u for part in got for u in part], len(all_)))
    elif order == "listed":
        place = {f"{t['id']}.{x['id']}": k for t in bank.pack.types for k, x in enumerate(t.get("subtypes") or [])}
        us = [u for p, part in zip(parts, got) for u in sorted(easy(part), key=lambda u: place.get(f"{u[0].type}.{u[0].subtype}", 99) if p.get("by_topic") else 0)]
    elif order == "first":
        rest = [u for part in got[1:] for u in part]
        us = easy(got[0]) + rnd.sample(rest, len(rest))
    elif order == "blocks":
        runs = [run for p, part in zip(parts, got) for run in ([[u] for u in part] if "sets" in p else [part])]
        us = [u for run in rnd.sample(runs, len(runs)) for u in run]
    else:
        us = rnd.sample(all_ := [u for part in got for u in part], len(all_))
    return [q for u in us for q in u]


# ---- a whole test ----
def test_parts(pack: ExamPack, seed: str = "") -> list[dict[str, Any]]:
    """[{section, block, unscored?}] in the order of the real test. Where the real order is not known beforehand, `seed` deals one."""
    plan, blocks, rnd = pack.full_test, {s["id"]: s["blocks"] for s in pack.sections}, random.Random(seed)
    if plan:
        ids = [p["section"] if isinstance(p["section"], str) else rnd.choice(p["section"]) for p in plan["parts"]]
        flags = [bool(p.get("unscored")) for p in plan["parts"]]
        turns = list(zip(ids, flags))
        if plan.get("order") == "any":
            rnd.shuffle(turns)
    else:                                                   # nobody has written this exam's down: sections take turns
        rows = [(turn * len(s["blocks"]) + k, s["id"]) for s in pack.sections if not s.get("optional")
                for turn in range(max(1, round(s["scored_questions_per_test"] / sum(b["questions"] for b in s["blocks"])))) for k in range(len(s["blocks"]))]
        turns = [(sid, False) for _, sid in sorted(rows, key=lambda r: r[0])]
    at: Counter[str] = Counter()
    out = []
    for sid, unscored in turns:
        out.append({"section": pack.section_by_id[sid], "block": blocks[sid][at[sid] % len(blocks[sid])]} | ({"unscored": True} if unscored else {}))
        at[sid] += 1
    return out


def break_after(pack: ExamPack, done: int, of: int) -> int | None:
    """Minutes off once `done` sections of a test with `of` are finished. 0: none there. None: not known, as for a published test laid out another way."""
    extra = sum(bool(s.get("optional")) for s in pack.sections)              # taken last, so what comes before is the same
    plan = pack.full_test
    return next((b["minutes"] for b in plan.get("breaks") or [] if b["after"] == done), None if plan.get("order") == "chosen" else 0) if plan and 0 <= of - len(plan["parts"]) <= extra else None
