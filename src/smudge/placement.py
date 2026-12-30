"""A short check of where to start in a section. A few answers say little, so this is a starting guess that practice overrules.

`estimate` weighs every level from 1 to 4 by how well it explains the answers, starting from the belief that most students are near the middle. A right answer
can be a guess, so it moves the level up by less than a wrong one moves it down.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any

QUESTIONS = 5                                   # scripts/simulate_placement.py: a level or more off for 15 students in 100, against 33 with no check. Ten would make it 10
MIX = (2, 3, 2, 4, 3)                           # picking each from the last answer was hardly better than a fixed mix, so the whole check is dealt at once
STEP, GUESS = 1.1, .2                           # log-odds a level is worth, and right by guessing
_AT = math.log(.625 / .375)                     # at their own level a student gets 70% right, guesses included
_GRID = [1 + k / 20 for k in range(61)]


def estimate(seen: list[tuple[int, bool]]) -> float:
    """[(level of the question, right?)] -> the level to start at, 1.0 to 4.0. No answers: the middle."""
    total = mean = 0.0
    for x in _GRID:
        w = math.exp(-((x - 2.5) ** 2) / (2 * .9 ** 2))
        for level, ok in seen:
            p = GUESS + (1 - GUESS) / (1 + math.exp(-(STEP * (x - level) + _AT)))
            w *= p if ok else 1 - p
        total, mean = total + w, mean + w * x
    return mean / total


def named(level: float) -> int:
    """The label to say, 1 to 4. A few answers never pull the guess far from the middle, so the cuts are narrower than half a level."""
    return 1 + (level >= 1.8) + (level >= 2.6) + (level >= 3.2)


def deal(bank: Any, section: str, n: int, seed: str, only: set[str]) -> list[Any]:
    """`n` new questions over different topics and a spread of levels. Where passages are shared, two or three to a passage, so nobody reads five."""
    pool, rnd = [q for q in bank.pool(section, "new") if q.id in only], random.Random(seed)
    shared = Counter(q.passage for q in pool if q.passage)
    if sum(v for v in shared.values() if v > 1) * 2 > len(pool):
        return bank.choose(section, "new", n, seed, None, {q.type: 2.6 for q in pool}, cap=3, only=only)
    got: list[Any] = []
    for level in (MIX * n)[:n]:
        used, fams = Counter(q.type for q in got), {q.family for q in got}
        left = [q for q in pool if q.family not in fams]
        if left:
            got.append(min(left, key=lambda q: (abs(q.difficulty - level) + used[q.type], rnd.random())))
    return sorted(got, key=lambda q: q.difficulty)
