"""When to see a word again: FSRS-5, the open Free Spaced Repetition Scheduler, with its published default weights. Standard library only.

A word is `known` only after 3 recalls in a row on 2 or more days with a week of memory behind it. Tapping Good three times in one sitting never gets there.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

W = (0.40255, 1.18385, 3.173, 15.69105, 7.1949, 0.5345, 1.4604, 0.0046, 1.54575, 0.1192, 1.01925, 1.9395, 0.11, 0.29605, 2.2698, 0.2315, 2.9898, 0.51655, 0.6621)
GRADES = {"again": 1, "hard": 2, "good": 3, "easy": 4}
FACTOR, KEEP = 19 / 81, 0.90                    # curve R(t) = (1 + FACTOR t/S)^-0.5, due when R falls to KEEP
KNOWN_REPS, KNOWN_DAYS, KNOWN_STABILITY = 3, 2, 7.0


def recall(stability: float, days: float) -> float:
    """The chance it is still remembered after `days`."""
    return (1 + FACTOR * max(0.0, days) / stability) ** -0.5 if stability > 0 else 0.0


def interval(stability: float) -> float:
    return min(36500.0, stability / FACTOR * (KEEP ** -2 - 1))


def _first_difficulty(g: int) -> float:
    return min(10.0, max(1.0, W[4] - math.exp(W[5] * (g - 1)) + 1))


def review(state: dict[str, Any] | None, grade: str, now: datetime) -> dict[str, Any]:
    """The word's memory after one review. Keys: s, d, reps, lapses, days (distinct), last, counted, due."""
    g, st = GRADES[grade], state or {}
    s, d, last = st.get("s") or 0.0, st.get("d") or 0.0, st.get("last") and datetime.fromisoformat(st["last"])
    reps, lapses, days = st.get("reps", 0), st.get("lapses", 0), st.get("days", 0)
    counted = st.get("counted") and datetime.fromisoformat(st["counted"])
    early = False
    if not s:
        s, d = W[g - 1], _first_difficulty(g)
    else:
        gone = max(0.0, (now - last).total_seconds() / 86400) if last else 0.0
        r, was = recall(s, gone), d
        if gone < 1 and g > 1 and st.get("due") and now < datetime.fromisoformat(st["due"]):
            early = True                        # practice before it is due teaches nothing new about memory
        else:
            d = min(10.0, max(1.0, W[7] * _first_difficulty(4) + (1 - W[7]) * (d - W[6] * (g - 3) * (10 - d) / 9)))
            if gone < 1:
                same = max(.01, s * math.exp(W[17] * (g - 3 + W[18])))
                s = min(s, same) if g == 1 else same
            elif g == 1:
                s = max(.01, min(s, W[11] * was ** -W[12] * ((s + 1) ** W[13] - 1) * math.exp(W[14] * (1 - r))))
            else:
                s *= 1 + math.exp(W[8]) * (11 - was) * s ** -W[9] * (math.exp(W[10] * (1 - r)) - 1) * (W[15] if g == 2 else 1) * (W[16] if g == 4 else 1)
        lapses += g == 1
    if g == 1:
        reps, days, counted, due = 0, 0, None, now
    else:
        reps += 1
        if not counted or now - counted >= timedelta(hours=20):
            days, counted = days + 1, now
        due = datetime.fromisoformat(st["due"]) if early else now + timedelta(days=max(.25, interval(s)))
    iso = lambda t: t and t.isoformat(timespec="seconds")  # noqa: E731
    return {"s": round(s, 4), "d": round(d, 4), "reps": reps, "lapses": lapses, "days": days, "last": iso(now), "counted": iso(counted), "due": iso(due)}


def status(state: dict[str, Any] | None) -> str:
    if not state:
        return "new"
    return "known" if state["reps"] >= KNOWN_REPS and state["days"] >= KNOWN_DAYS and state["s"] >= KNOWN_STABILITY else "learning"
