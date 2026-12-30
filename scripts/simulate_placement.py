"""How far to trust a short level check: made-up students, made-up answers. Run it to see the table that docs/STUDY.md quotes.

A student's level is on the bank's own scale, 1 to 4. A question at their level goes right 70% of the time (five choices, so 20% by guessing), and one level
is worth `STEP` log-odds. Our difficulty labels are guesses, so each question is really harder or easier than its label by a random amount.
"""
import math
import random
import sys

sys.path.insert(0, "src")
from smudge.placement import MIX, estimate  # noqa: E402

STEP, GUESS, OFFSET = 1.1, .2, math.log(.625 / .375)


def next_level(seen: list[tuple[int, bool]]) -> int:
    """The level that would tell the most: where right and wrong are about as likely."""
    return min(4, max(1, round(estimate(seen) + .4)))


def answers(level: float, label: int, noise: float, rnd: random.Random) -> bool:
    return rnd.random() < GUESS + (1 - GUESS) / (1 + math.exp(-(STEP * (level - label - rnd.gauss(0, noise)) + OFFSET)))


def run(n: int, noise: float, adaptive: bool, students: int = 20000, seed: int = 1) -> tuple[float, float]:
    rnd, off, far = random.Random(seed), 0.0, 0
    for _ in range(students):
        level, seen = min(4.0, max(1.0, rnd.gauss(2.5, .9))), []
        for k in range(n):
            label = next_level(seen) if adaptive else MIX[k % 5]
            seen.append((label, answers(level, label, noise, rnd)))
        gap = abs((estimate(seen) if n else 2.0) - level)
        off, far = off + gap, far + (gap >= 1)
    return off / students, far / students


if __name__ == "__main__":
    print("questions  labels right: average miss, off by a level or more | labels rough: the same, fixed set | rough, each picked from the last answer")
    for n in (0, 3, 4, 5, 6, 8, 10, 15, 20):
        a, b, c = run(n, 0, True), run(n, .7, False), run(n, .7, True)
        print(f"{n:9}  {a[0]:.2f} {a[1]:4.0%} | {b[0]:.2f} {b[1]:4.0%} | {c[0]:.2f} {c[1]:4.0%}")
