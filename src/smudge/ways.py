"""Ways to study: cards, quick rounds, guided lessons, and which of them suit a topic. The content is data (docs/STUDY.md); progress is in study_cards and study_tries.

A quick round uses its own short texts, never a bank question, so it cannot use one up. A lesson uses bank questions, and its two guided ones go on record as helped.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from functools import lru_cache
from typing import Any

from smudge.exams import ExamPack, exam_search_dirs, list_exams, load_exam

WAYS = ("cards", "lesson", "spot", "tutor", "timed")
KINDS = ("rule", "formula", "pattern", "trap")
EMPTY: dict[str, Any] = {"ways": {}, "cards": [], "spots": [], "lessons": []}


def pack_of(exam: str) -> dict[str, Any]:
    path = next((p for d in exam_search_dirs() if (p := d / exam / "study.json").exists()), None)
    return _read(str(path), path.stat().st_mtime_ns) if path else EMPTY


@lru_cache(maxsize=16)
def _read(path: str, stamp: int) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return EMPTY | json.load(f)


def under(scope: str, top: str | None) -> bool:
    return not top or scope == top or scope.startswith(top + ".")


def topic_of(pack: ExamPack, scope: str) -> str | None:
    """The topic a scope belongs to: itself, or the one above a sub-topic. None for a section, or a name that is not here."""
    up = scope.rpartition(".")[0]
    return scope if scope in pack.type_by_id else up if up in pack.type_by_id else None


def nearest(rows: list[dict[str, Any]], pack: ExamPack, scope: str) -> dict[str, Any] | None:
    """The lesson, or the quick round, a scope opens: its own, else its topic's."""
    by = {x["scope"]: x for x in rows}
    return by.get(scope) or by.get(topic_of(pack, scope) or "")


def in_order(rows: list[dict[str, Any]], pack: ExamPack, topic: str) -> list[dict[str, Any]]:
    """What a topic holds: the whole topic's first, then its sub-topics' in the order the exam lists them."""
    by = {x["scope"]: x for x in rows}
    return [by[s] for s in (topic, *(f"{topic}.{u['id']}" for u in pack.type_by_id[topic].get("subtypes") or [])) if s in by]


def taught(lesson: dict[str, Any]) -> list[str]:
    """The questions a lesson teaches with: the worked one, then the shared ones."""
    return [p.get("question") for p in (lesson.get("worked") or {}, *(lesson.get("faded") or []))]


def options(pack: ExamPack, spot: dict[str, Any]) -> list[dict[str, str]]:
    rows = spot.get("options") or (pack.type_by_id.get(spot["scope"]) or {}).get("subtypes") or []
    return [{"id": r["id"], "name": r["name"]} for r in rows]


def check(exam: str, bank: dict[str, dict[str, Any]] | None = None) -> list[str]:
    """Everything wrong with a test's study pack, in plain words."""
    pack, d, bad = load_exam(exam), pack_of(exam), []
    types = pack.type_by_id
    scopes = set(types) | {f"{t}.{u['id']}" for t, x in types.items() for u in x.get("subtypes") or []}
    here = lambda q, s: f"{q['type']}.{q.get('subtype')}" == s if s not in types else q["type"] == s  # noqa: E731
    idea = lambda i: bank[i].get("family") or i  # noqa: E731
    if bank is None:
        from smudge.bank import pack_files, read_pack
        bank = {i["id"]: i for p in pack_files() if p.parent.name == exam for i in read_pack(p).get("items") or []}
    ids = Counter([c.get("id") for c in d["cards"]] + [i.get("id") for s in d["spots"] for i in s.get("items") or []])
    bad += [f"id {i!r} is used {n} times or missing" for i, n in ids.items() if n > 1 or not i]
    for c in d["cards"]:
        w = f"card {c.get('id')}"
        if c.get("scope") not in scopes:
            bad.append(f"{w}: no topic {c.get('scope')!r}")
        if c.get("kind") not in KINDS:
            bad.append(f"{w}: kind is one of {', '.join(KINDS)}")
        if not str(c.get("front") or "").strip() or not str(c.get("back") or "").strip():
            bad.append(f"{w}: needs a front and a back")
    for what, rows in (("round", d["spots"]), ("lesson", d["lessons"])):
        bad += [f"{what} {s}: there are {n} of them. One for each topic or sub-topic" for s, n in Counter(x.get("scope") for x in rows).items() if n > 1]
    for s in d["spots"]:
        w = f"round {s.get('scope')}"
        if s.get("scope") not in scopes:
            bad.append(f"{w}: this exam has no such topic or sub-topic")
            continue
        opts = {o["id"] for o in options(pack, s)}
        if s["scope"] not in types and not s.get("options"):
            bad.append(f"{w}: a sub-topic's round needs its own `options`: 2 to 7 of {{id, name}}")
            continue
        if not 2 <= len(opts) <= 7:
            bad.append(f"{w}: needs 2 to 7 options, has {len(opts)}")
        if not s.get("ask") or len(s.get("items") or []) < 8:
            bad.append(f"{w}: needs `ask` and 8 or more items")
        used = Counter(i.get("answer") for i in s.get("items") or [])
        bad += [f"{w}: no item for {o}" for o in sorted(opts - set(used))]
        bad += [f"{w}, {i.get('id')}: {why}" for i in s.get("items") or [] for why, no in (("answer is not an option", i.get("answer") not in opts), ("needs text and why", not i.get("text") or not i.get("why"))) if no]
    teach = {f: x.get("scope") for x in d["lessons"] for i in taught(x) if i in bank for f in (idea(i),)}     # an idea -> a lesson that teaches with it
    for x in d["lessons"]:
        w, n = f"lesson {x.get('scope')}", len(x.get("steps") or [])
        if x.get("scope") not in scopes:
            bad.append(f"{w}: this exam has no such topic or sub-topic")
            continue
        kind = "topic" if x["scope"] in types else "sub-topic"
        if not x.get("idea") or not 3 <= n <= 4:
            bad.append(f"{w}: needs `idea` and 3 or 4 steps")
        parts = [x.get("worked") or {}, *(x.get("faded") or [])]
        if len(parts) != 3 or len({p.get("question") for p in parts}) != 3:
            bad.append(f"{w}: needs one worked and two faded questions, all different")
        for p in parts:
            q = bank.get(p.get("question") or "")
            if not q or not here(q, x["scope"]):
                bad.append(f"{w}: {p.get('question')!r} is not a question of this {kind}" + (f". It is in {q['type']}.{q.get('subtype')}" if q else ""))
            if len(p.get("steps") or []) != n:
                bad.append(f"{w}, {p.get('question')}: needs {n} steps")
        own = x.get("alone") or []
        fams = [idea(i) for i in (*(p.get("question") for p in parts), *own) if i in bank]
        bad += [f"{w}: alone {i!r} is not a question of this {kind}" for i in own if i not in bank or not here(bank[i], x["scope"])]
        if len(set(fams)) != len(fams):
            bad.append(f"{w}: two of its questions are the same idea")
        for i in (*taught(x), *own):                        # seen in one lesson, it cannot be new in another
            if i in bank and (other := teach.get(idea(i))) not in (None, x["scope"]):
                bad.append(f"{w}: the lesson for {other} already teaches with the idea in {i!r}")
        if kind == "sub-topic" and not {idea(i) for i, q in bank.items() if here(q, x["scope"])} - set(teach):
            bad.append(f"{w}: nothing is left in it to do alone. It needs a question no lesson teaches with")
        for p in parts[1:]:
            for k, st in enumerate(p.get("steps") or [], 1):
                o = st.get("options") or [] if isinstance(st, dict) else []
                if not isinstance(st, dict) or not st.get("ask") or not st.get("say") or not 2 <= len(o) <= 5 or len(set(o)) != len(o) or st.get("answer") not in range(len(o)):
                    bad.append(f"{w}, {p.get('question')} step {k}: needs ask, 2 to 5 different options, answer and say")
    have = {w: {topic_of(pack, x.get("scope") or "") for x in d[k]} for w, k in (("cards", "cards"), ("spot", "spots"), ("lesson", "lessons"))}       # a sub-topic's count for its topic
    bad += [f"ways {t}: this exam has no such topic. A sub-topic follows its topic's" for t in d["ways"] if t not in types]
    for t in types if d is not EMPTY else ():
        ws = d["ways"].get(t) or []
        if not 2 <= len(ws) <= 3 or len(set(ws)) != len(ws) or set(ws) - set(WAYS):
            bad.append(f"ways {t}: two or three of {', '.join(WAYS)}")
        bad += [f"ways {t}: there are no {w} here" for w in ws if w in have and t not in have[w]]
    return bad


def main(argv: list[str]) -> int:
    what, exams = (argv or ["check"])[0], argv[1:] or list_exams()
    code = 0
    for e in exams:
        d = pack_of(e)
        if what == "check":
            bad = check(e)
            code |= bool(bad)
            print(f"{e}: {'no study pack' if d is EMPTY else 'fine' if not bad else ''}", *bad, sep="\n  " if bad else "")
        else:
            print(f"{e}: {len(d['cards'])} cards, {sum(len(s['items']) for s in d['spots'])} quick ones in {len(d['spots'])} rounds, {len(d['lessons'])} lessons")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
