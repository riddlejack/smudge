"""A first look at everything a student has already done: what stands out, worked out by code from the whole record.

Each finding compares one kind of question with the rest of the same student's answers, never with other students. A
difference is kept only when chance is an unlikely reason for it, allowing for how many comparisons were made
(Benjamini-Hochberg). An AI reads these and the misses behind them. It is not asked to count."""
from __future__ import annotations

from collections import Counter, defaultdict
from math import exp, lgamma
from statistics import median
from typing import Any

from smudge.record import Record

LEAST = 12                 # judgment: fewer answers than this on either side and nothing is said
CHANCE = 0.05              # share of findings allowed to be luck
GAP = 30 * 60              # seconds: a longer break starts a new sitting
LONG = 25                  # answers into one sitting before it counts as late


def _ln(n: int, k: int) -> float:
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)


def odds(wrong: int, n: int, wrong_rest: int, n_rest: int) -> float:
    """How often luck alone would split the misses at least this unevenly (Fisher's exact test, both sides)."""
    total, miss = n + n_rest, wrong + wrong_rest
    base = _ln(total, n)
    p = [exp(_ln(miss, k) + _ln(total - miss, n - k) - base) for k in range(max(0, n - (total - miss)), min(miss, n) + 1)]
    here = p[wrong - max(0, n - (total - miss))]
    return min(1.0, sum(x for x in p if x <= here * (1 + 1e-9)))


def _sittings(rows: list[dict[str, Any]]) -> None:
    """How far into a sitting each answer came, and if the one before was a miss. Left out where a site gave only a date."""
    same = Counter(r["answered_at"] for r in rows)
    at, last = 0, None
    for r in rows:
        if same[r["answered_at"]] > 2:
            continue
        near = last is not None and (r["dt"] - last["dt"]).total_seconds() < GAP
        at = at + 1 if near else 1
        r["_at"], r["_after_miss"] = at, last["correct"] is False if near else None
        last = r


def look(rec: Record) -> dict[str, Any]:
    rows = [dict(r) for r in rec.dated if r["first_sight"] and not r["aided"] and r["correct"] is not None]
    rows.sort(key=lambda r: r["dt"])
    if len(rows) < 2 * LEAST:
        return {"answers": len(rows), "need": 2 * LEAST - len(rows), "findings": [], "level": []}
    _sittings(rows)
    pace = {t: median(v) for t, v in _by(rows, "qtype", "seconds").items() if len(v) >= 8}
    for r in rows:
        r["_pace"] = r["seconds"] / pace[r["qtype"]] if r["seconds"] and r["qtype"] in pace else None
    third = len(rows) // 3
    cuts: list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]]]] = []

    def cut(kind: str, name: str, rs: list[dict[str, Any]], test: Any) -> None:
        cuts.append((kind, name, [r for r in rs if test(r) is True], [r for r in rs if test(r) is False]))

    for s in rec.pack.sections:
        mine = [r for r in rows if r["section"] == s["id"]]
        cut("section", s["name"], rows, lambda r, s=s: r["section"] == s["id"])
        for t in rec.pack.types:
            if t["section"] == s["id"]:
                cut("topic", rec.names(t["id"]), mine, lambda r, t=t: r["qtype"] == t["id"])
                cut("trend", rec.names(t["id"]), [r for r in rows[:third] + rows[-third:] if r["qtype"] == t["id"]], lambda r, d=rows[-third]["dt"]: r["dt"] >= d)
        timed = [r for r in mine if r["_pace"]]
        cut("fast", s["name"], timed, lambda r: r["_pace"] < 0.6)
        cut("slow", s["name"], timed, lambda r: r["_pace"] > 1.6)
        cut("clock", s["name"], mine, lambda r: r["clock"] != "untimed")
    sat = [r for r in rows if "_at" in r]
    cut("late", f"after {LONG} questions in one sitting", sat, lambda r: r["_at"] > LONG)
    cut("after_miss", "right after a miss", [r for r in sat if r["_after_miss"] is not None], lambda r: r["_after_miss"])

    tried = []
    for kind, name, a, b in cuts:
        if len(a) >= LEAST and len(b) >= LEAST:
            wa, wb = (sum(1 for r in x if not r["correct"]) for x in (a, b))
            tried.append((odds(wa, len(a), wb, len(b)), kind, name, a, b, wa, wb))
    tried.sort(key=lambda t: t[0])
    keep = max((i for i, t in enumerate(tried, 1) if t[0] <= CHANCE * i / len(tried)), default=0)
    out = []
    for p, kind, name, a, b, wa, wb in tried[:keep]:
        more = wa / len(a) - wb / len(b)
        out.append({"kind": kind, "what": name, "weak": more > 0, "wrong": wa, "of": len(a), "rest_wrong": wb, "rest_of": len(b), "says": _says(kind, name, wa, len(a), wb, len(b)),
                    "extra_misses": round(more * len(a), 1), "luck": "under 1 in 1,000" if p < 0.001 else f"about 1 in {round(1 / p):,}",
                    "examples": [r["id"] for r in reversed(a) if not r["correct"]][:6] if more > 0 else [], "ids": [r["id"] for r in reversed(a) if not r["correct"]]})
    twice = Counter(r["question_id"] for r in rec.dated if r["correct"] is False)
    return {"answers": len(rows), "from": rows[0]["day"].isoformat(), "to": rows[-1]["day"].isoformat(), "wrong": sum(1 for r in rows if not r["correct"]), "compared": len(tried),
            "findings": sorted(out, key=lambda f: -f["extra_misses"]), "missed_more_than_once": sum(1 for n in twice.values() if n > 1),
            "level": [] if len({r["difficulty"] for r in rows}) < 2 else [{"level": k, "wrong": sum(1 for x in v if not x), "of": len(v)} for k, v in sorted(_by(rows, "difficulty", "correct", none=False).items())],
            "not_enough": sorted({n for k, n, a, _ in cuts if k == "topic" and len(a) < LEAST})}


def _by(rows: list[dict[str, Any]], key: str, val: str, none: bool = True) -> dict[Any, list[Any]]:
    out: dict[Any, list[Any]] = defaultdict(list)
    for r in rows:
        if r[key] is not None and (r[val] or not none):
            out[r[key]].append(r[val])
    return out


def _says(kind: str, name: str, w: int, n: int, wr: int, nr: int) -> str:
    a, b = f"{w:,} wrong of {n:,} ({w / n:.0%})", f"{wr:,} of {nr:,} ({wr / nr:.0%})"
    return {"section": f"{a}, against {b} in the rest of the test.",
            "topic": f"{a}, against {b} in the rest of the section.",
            "trend": f"{a} in the latest third of your answers, against {b} in the first third.",
            "fast": f"Well under your usual time for the topic: {a}, against {b} otherwise.",
            "slow": f"Well over your usual time for the topic: {a}, against {b} otherwise. Hard questions take longer, so part of this is the question.",
            "clock": f"{a}, against {b} untimed.",
            "late": f"{a}, against {b} earlier in a sitting.",
            "after_miss": f"{a}, against {b} after a right answer."}[kind]
