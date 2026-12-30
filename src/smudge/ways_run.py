"""Doing the ways to study: dealing cards and quick rounds, checking them, running a lesson, building a test, and a topic's own page.

Cards and quick rounds are kept in study_tries, apart from answers: naming a gap is not answering a question, so it never moves a rate or closes a gap.
A lesson is an ordinary set. Its guided cards are marked helped before they are answered, so only the ones done alone count.
"""
from __future__ import annotations

import copy
import json
import random
import secrets
from collections import Counter, defaultdict
from datetime import timedelta
from typing import Any, Callable

from smudge import fsrs, sets, shape, study, ways
from smudge.api.http import ApiError
from smudge.contract import iso_utc
from smudge.deal import Bank, Q, save_set
from smudge.mastery import RULE, estimate_of
from smudge.official import library
from smudge.record import Record, scope_of
from smudge.store import Store

ROUND = 12
ROUND_COUNTS = 12           # a round stopped early sets no best
ALONE = 3                   # questions done alone at the end of a lesson


def need_scope(rec: Record, scope: str | None) -> str:
    if not scope or not isinstance(scope, str) or not rec.names(scope):
        raise ApiError(404, "That topic is not in this test.", "Pick one from Practice.")
    return scope


def title_of(rec: Record, scope: str) -> str:
    """The name at the top of a page: a section in full, not its short form."""
    return (rec.pack.section_by_id.get(scope) or {}).get("name") or rec.names(scope) or scope


def type_of(rec: Record, scope: str) -> dict[str, Any] | None:
    """The topic a scope belongs to: itself, or the topic above a sub-topic. None for a whole section."""
    return rec.pack.type_by_id.get(scope) or rec.pack.type_by_id.get(scope.rpartition(".")[0])


# ---- cards ----
def _states(rec: Record) -> dict[str, Any]:
    return {r["card_id"]: r for r in rec.con.execute("SELECT * FROM study_cards WHERE exam_id = ?", (rec.pack.id,))}


def _in(rec: Record, card_scope: str, scope: str | None) -> bool:
    return not scope or rec.names.section.get(card_scope) == scope or ways.under(card_scope, scope)


def cards_of(rec: Record, scope: str | None, states: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Cards here, each with where it stands. A sub-topic with none of its own shows its topic's."""
    st, every = states if states is not None else _states(rec), ways.pack_of(rec.pack.id)["cards"]
    got = [c for c in every if _in(rec, c["scope"], scope)]
    if scope and not got and (t := type_of(rec, scope)):
        got = [c for c in every if c["scope"] == t["id"]]
    now, out = iso_utc(rec.now), []
    for c in got:
        s = st.get(c["id"])
        out.append({"id": c["id"], "scope": c["scope"], "topic_name": rec.names(c["scope"]) or "", "kind": c["kind"], "front": c["front"], "back": c["back"], "example": c.get("example"),
                    "state": ("new", "learning", "known")[s["stage"] if s else 0], "due_at": s and s["due_at"], "due": bool(s and s["due_at"] <= now)})
    return out


def tally_cards(cards: list[dict[str, Any]]) -> dict[str, int]:
    n = Counter(c["state"] for c in cards)
    return {"total": len(cards), "due": sum(c["due"] for c in cards), "new": n["new"], "learning": n["learning"], "known": n["known"]}


def next_cards(rec: Record, scope: str | None, n: int, every: bool = False) -> dict[str, Any]:
    cards = cards_of(rec, scope and need_scope(rec, scope))
    due = sorted((c for c in cards if c["due"]), key=lambda c: c["due_at"])
    got = cards if every else (due + [c for c in cards if c["state"] == "new"])[:max(1, min(100, n))]
    soon = min((c["due_at"] for c in cards if c["due_at"] and not c["due"]), default=None)
    return {"scope": scope or "", "name": title_of(rec, scope) if scope else rec.pack.name, "counts": tally_cards(cards), "cards": got, "next_due": soon}


def grade_card(rec: Record, cid: str, grade: str, ms: Any, request: str | None) -> dict[str, Any]:
    c = next((c for c in ways.pack_of(rec.pack.id)["cards"] if c["id"] == cid), None)
    if not c:
        raise ApiError(404, "That card is not here any more.")
    if grade not in ("again", "hard", "good"):
        raise ApiError(400, "Grade is again, hard or good.")
    if not _done(rec, request):
        old = rec.con.execute("SELECT fsrs_json FROM study_cards WHERE card_id = ?", (cid,)).fetchone()
        st = fsrs.review(old and json.loads(old[0]), grade, rec.now)
        rec.con.execute("INSERT INTO study_cards(card_id, exam_id, stage, fsrs_json, due_at, last_at) VALUES (?,?,?,?,?,?) ON CONFLICT(card_id) DO UPDATE SET"
                        " stage = excluded.stage, fsrs_json = excluded.fsrs_json, due_at = excluded.due_at, last_at = excluded.last_at",
                        (cid, rec.pack.id, 2 if fsrs.status(st) == "known" else 1, json.dumps(st), st["due"], st["last"]))
        _try(rec, "card", cid, c["scope"], given=grade, correct=grade != "again", ms=ms, request=request)
    return next(x for x in cards_of(rec, c["scope"]) if x["id"] == cid)


def _done(rec: Record, request: str | None) -> bool:
    return bool(request and rec.con.execute("SELECT 1 FROM study_tries WHERE request = ?", (request,)).fetchone())


def _try(rec: Record, kind: str, item: str, scope: str, *, given: Any, correct: bool, ms: Any = None, request: str | None = None, round_: str | None = None) -> None:
    rec.con.execute("INSERT INTO study_tries(exam_id, kind, item, scope, round, given, correct, ms, at, request) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (rec.pack.id, kind, item, scope, round_, None if given is None else str(given)[:200], int(correct), None if ms is None else sets.whole_number(ms, "The time", 0, 600_000), iso_utc(rec.now), request))


# ---- quick rounds ----
def _spot(rec: Record, scope: str, bests: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """A scope's own round, else its topic's. A topic with rounds only for its sub-topics opens the one to do next."""
    spots = ways.pack_of(rec.pack.id)["spots"]
    if s := ways.nearest(spots, rec.pack, scope):
        return s
    inside = ways.in_order(spots, rec.pack, scope) if scope in rec.pack.type_by_id else []
    of = lambda s: best(rec, s["scope"]) if bests is None else bests[s["scope"]]  # noqa: E731
    return min(inside, key=lambda s: (b := of(s)) and b["right"] / b["of"] or 0, default=None)


def best(rec: Record, scope: str) -> dict[str, Any] | None:
    """The best round here: most right, then fastest."""
    r = rec.con.execute("SELECT sum(correct) AS ok, count(*) AS n, sum(ms) AS ms, min(at) AS at FROM study_tries WHERE exam_id = ? AND kind = 'spot' AND scope = ? AND round IS NOT NULL"
                        " GROUP BY round HAVING count(*) >= ? ORDER BY 1.0 * sum(correct) / count(*) DESC, 1.0 * sum(ms) / count(*) LIMIT 1", (rec.pack.id, scope, ROUND_COUNTS)).fetchone()
    return {"right": r["ok"], "of": r["n"], "ms": round((r["ms"] or 0) / r["n"]), "at": r["at"]} if r else None


def spot_round(rec: Record, scope: str, n: int = ROUND) -> dict[str, Any]:
    """Mixed, weak ones first: missed or slow last time, then never seen, then longest ago. One already seen says so."""
    s = _spot(rec, need_scope(rec, scope))
    if not s:
        raise ApiError(404, "There is no quick round for this topic.", "Try its guided lesson.")
    last: dict[str, Any] = {}
    mine = {i["id"] for i in s["items"]}
    for r in rec.con.execute("SELECT item, correct, ms, at FROM study_tries WHERE exam_id = ? AND kind = 'spot' ORDER BY id", (rec.pack.id,)):
        if r["item"] in mine:                               # by the item, not the scope: one that moved to a sub-topic's round has still been seen
            last[r["item"]] = r
    rnd = random.Random(secrets.token_hex(4))
    slow = sorted(r["ms"] or 0 for r in last.values())[len(last) * 2 // 3] if last else 0

    def rank(i: dict[str, Any]) -> tuple[int, str, float]:
        r = last.get(i["id"])
        return (1, "", rnd.random()) if not r else (0, r["at"], 0) if not r["correct"] else (2 if (r["ms"] or 0) >= slow else 3, r["at"], 0)

    by: dict[str, list[Any]] = defaultdict(list)
    for i in sorted(s["items"], key=rank):
        by[i["answer"]].append(i)
    got: list[Any] = []
    while len(got) < min(max(4, n), len(s["items"])):           # every kind takes a turn, so the round stays mixed
        for k in rnd.sample(list(by), len(by)):
            if by[k] and len(got) < n:
                got.append(by[k].pop(0))
        if not any(by.values()):
            break
    rnd.shuffle(got)
    return {"round": "r" + secrets.token_hex(6), "scope": s["scope"], "name": rec.names(s["scope"]), "ask": s["ask"], "options": ways.options(rec.pack, s), "best": best(rec, s["scope"]),
            "items": [{"id": i["id"], "text": i["text"], "met": last[i["id"]]["at"] if i["id"] in last else None} for i in got]}


def check_spot(rec: Record, iid: str, given: Any, ms: Any, round_: str | None, request: str | None) -> dict[str, Any]:
    s, i = next(((s, i) for s in ways.pack_of(rec.pack.id)["spots"] for i in s["items"] if i["id"] == iid), (None, None))
    if not s or not i:
        raise ApiError(404, "That one is not here any more.")
    if not isinstance(given, str) or given not in {o["id"] for o in ways.options(rec.pack, s)}:
        raise ApiError(400, "Pick one of the options.")
    if not _done(rec, request):
        _try(rec, "spot", iid, s["scope"], given=given, correct=given == i["answer"], ms=ms, request=request, round_=str(round_)[:40] if round_ else None)
    return {"correct": given == i["answer"], "answer": i["answer"], "why": i["why"], "best": best(rec, s["scope"])}


# ---- a guided lesson ----
def _part(exam: str, qid: str) -> tuple[dict[str, Any], dict[str, Any]] | tuple[None, None]:
    """The lesson that teaches with a question, and its part there. No two lessons teach with the same one (ways.check)."""
    return next(((x, p) for x in ways.pack_of(exam)["lessons"] for p in (x["worked"], *x["faded"]) if p["question"] == qid), (None, None))


def lessons_done(rec: Record) -> dict[str, dict[str, Any]]:
    """A lesson's scope -> when it was last `done_at`, and the set where it is still `open`. One never begun is not here.

    A set's lesson is known by the worked question it began with, whose id never changes. So it is still the same lesson when its topic has been renamed,
    split, or made a sub-topic. When no lesson teaches with that question any more, the set's scope says which one it was."""
    out: dict[str, dict[str, Any]] = {}
    lessons = ways.pack_of(rec.pack.id)["lessons"]
    for r in rec.con.execute("SELECT s.id, s.scope, s.opened_at, s.closed_at, (SELECT c.question_id FROM cards c WHERE c.set_id = s.id AND c.guide = 'worked') AS worked,"
                             " EXISTS (SELECT 1 FROM cards c WHERE c.set_id = s.id AND c.answer_id IS NULL AND c.revealed_at IS NULL) AS cut_short"
                             " FROM sets s WHERE s.exam_id = ? AND s.way = 'lesson' ORDER BY s.opened_at", (rec.pack.id,)):
        x = next((x for x in lessons if x["worked"]["question"] == r["worked"]), None) or ways.nearest(lessons, rec.pack, r["scope"] or "")
        if x:
            d = out.setdefault(x["scope"], {"done_at": None, "open": None, "open_at": None})
            if r["closed_at"] is None:
                d["open"], d["open_at"] = r["id"], r["opened_at"]
            elif not r["cut_short"]:
                d["done_at"] = r["opened_at"]
    return out


def lesson_at(rec: Record, scope: str, did: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """The lesson a scope opens: its own, else its topic's. A topic with lessons only for its sub-topics opens the one to take next."""
    return ways.nearest(ways.pack_of(rec.pack.id)["lessons"], rec.pack, scope) or next_lesson(rec, scope, did)


def start_lesson(rec: Record, scope: str, request: str | None) -> dict[str, Any]:
    """One worked, one with the last step left out, one with every step asked, then new ones alone.

    A sub-topic opens its own lesson, or its topic's when it has none. The ones done alone come from the lesson's own list of questions its method fits.
    Without a list, or with all of those met, they come from the lesson's topic or sub-topic, and never from what another lesson teaches with."""
    if old := sets.already(rec.con, request):
        return sets.view(rec, old)
    did = lessons_done(rec)
    x = lesson_at(rec, need_scope(rec, scope), did)
    if not x:
        raise ApiError(404, "There is no guided lesson for this topic yet.", "Start a set, or ask the tutor.")
    scope = x["scope"]
    if on := did.get(scope, {}).get("open"):
        return sets.view(rec, on)
    bank = sets.bank_of(rec)
    rows = {r["id"]: r for r in rec.con.execute("SELECT id, family, passage_id, section, type, subtype, difficulty, test_id FROM questions WHERE type = ? AND exam_id = ? AND playable = 1 AND retired_at IS NULL", (ways.topic_of(rec.pack, scope), rec.pack.id))}
    guided = [Q(*tuple(rows[p["question"]])) for p in (x["worked"], *x["faded"]) if p["question"] in rows and not sets.in_timed_work(rec.con, p["question"])]
    if len(guided) < 1 + len(x["faded"]):
        raise ApiError(409, "Part of this lesson is in a section you have not finished.", "Finish the section, then come back.")
    if any(q.family in bank.saved for q in guided):
        raise ApiError(409, "Part of this lesson is in a full test you have built and not taken.", "Take that section first, or put its questions back.")
    by_id = {q.id: q for q in bank.questions}
    bank.held |= {q.family for q in guided} | {by_id[i].family for y in ways.pack_of(rec.pack.id)["lessons"] for i in ways.taught(y) if i in by_id}
    fresh = {q.family for q in bank.pool(scope, "new")}
    alone = [by_id[i] for i in x.get("alone") or [] if i in by_id and by_id[i].family in fresh][:ALONE]
    if not alone:
        alone = bank.choose(scope, "new", ALONE, request or secrets.token_hex(4), rec.stakes, {k: min(v, 2.0) for k, v in rec.level.items()}, cap=ALONE)
    sid = save_set(rec.con, bank, guided + alone, title=f"Lesson, {rec.names(scope)}", scope=scope, intent="pick", asked=len(guided) + ALONE, request=request)
    rec.con.execute("UPDATE sets SET way = 'lesson' WHERE id = ?", (sid,))
    for pos, how in enumerate(("worked", "last", "all")):
        rec.con.execute("UPDATE cards SET guide = ?, aided = 1 WHERE set_id = ? AND pos = ?", (how, sid, pos))
    return sets.view(rec, sid)


def missed_in(rec: Record) -> dict[str, tuple[int, int]]:
    """Sub-topic -> (missed, tried), first looks without help in the days a topic's rate counts."""
    out: dict[str, tuple[int, int]] = {}
    since = rec.today - timedelta(days=RULE["window_days"])
    for r in rec.dated:
        if r["subtype"] and r["first_sight"] and not r["aided"] and r["day"] > since:
            m, n = out.get(s := scope_of(r["qtype"], r["subtype"]), (0, 0))
            out[s] = (m + (not r["correct"] and not r["clock_miss"]), n + 1)
    return out


def lesson_costs(rec: Record) -> dict[str, float]:
    """Lesson -> the rate of misses in the worst sub-topic it is for. For ordering only, never shown: it holds a prior. One miss may be a slip, so it says nothing."""
    out: dict[str, float] = {}
    for s, (missed, tried) in missed_in(rec).items():
        if missed >= 2 and (x := ways.nearest(ways.pack_of(rec.pack.id)["lessons"], rec.pack, s)):
            out[x["scope"]] = max(out.get(x["scope"], 0.0), 1 - estimate_of(tried - missed, missed))
    return out


def next_lesson(rec: Record, topic: str, did: dict[str, dict[str, Any]], costs: dict[str, float] | None = None) -> dict[str, Any] | None:
    """Which of a topic's lessons to take: the last one left part way, then the one for the sub-topic that costs the most, then the next one in order. With all of them done, the one longest ago.

    An exam's outline gives a topic's share of the test and not a sub-topic's, so within a topic the highest rate of misses costs the most."""
    rows = ways.in_order(ways.pack_of(rec.pack.id)["lessons"], rec.pack, topic) if topic in rec.pack.type_by_id else []
    if len(rows) < 2:
        return rows[0] if rows else None
    if on := [x for x in rows if did.get(x["scope"], {}).get("open")]:
        return max(on, key=lambda x: did[x["scope"]]["open_at"])
    if todo := [x for x in rows if not did.get(x["scope"], {}).get("done_at")]:
        costs = lesson_costs(rec) if costs is None else costs
        return max(todo, key=lambda x: costs.get(x["scope"], 0.0))          # the first of them when nothing is known
    return min(rows, key=lambda x: did[x["scope"]]["done_at"])


def not_begun(rec: Record, scope: str) -> dict[str, Any] | None:
    """The lesson to begin here. In a topic: of those never opened, the one for the sub-topic that costs the most, else the first in order. In a sub-topic: the one it opens."""
    did = lessons_done(rec)
    lessons = ways.pack_of(rec.pack.id)["lessons"]
    here = ways.in_order(lessons, rec.pack, scope) if scope in rec.pack.type_by_id else [ways.nearest(lessons, rec.pack, scope)]
    todo = [x for x in here if x and x["scope"] not in did]
    costs = lesson_costs(rec) if len(todo) > 1 else {}
    return max(todo, key=lambda x: costs.get(x["scope"], 0.0), default=None)


def learn(rec: Record) -> dict[str, Any] | None:
    """The lesson that would save the most on a test, for an exam with lessons for its sub-topics: `missed` of `tried` in the sub-topic `where`. None until two are missed in one, and when its lesson is open or done."""
    lessons, did, best_ = ways.pack_of(rec.pack.id)["lessons"], lessons_done(rec), None
    inside = {ways.topic_of(rec.pack, x["scope"]) for x in lessons if x["scope"] not in rec.pack.type_by_id}
    for s, (missed, tried) in (missed_in(rec) if inside else {}).items():
        t, x = type_of(rec, s), ways.nearest(lessons, rec.pack, s)
        if missed < 2 or not t or t["id"] not in inside or not x or any(did.get(x["scope"], {}).values()):
            continue
        rank = t["test_weight"] / len(t["subtypes"]) * (1 - estimate_of(tried - missed, missed))        # a sub-topic's own share of the test is not published, so an even one
        if not best_ or rank > best_[0]:
            best_ = rank, {"scope": x["scope"], "name": rec.names(x["scope"]), "missed": missed, "tried": tried, "where": rec.names(s)}
    return best_ and best_[1]


def lesson_rows(rec: Record, topic: str) -> list[dict[str, Any]]:
    """A topic's lessons in order, for its page. Empty when all it has is one for the whole of it: that is a way to study it, not a list."""
    rows, did = ways.in_order(ways.pack_of(rec.pack.id)["lessons"], rec.pack, topic) if topic in rec.pack.type_by_id else [], lessons_done(rec)
    if not rows or [x["scope"] for x in rows] == [topic]:
        return []
    nxt, on = next_lesson(rec, topic, did), {o["id"]: {k: o[k] for k in ("id", "left", "total")} for o in sets.open_sets(rec, every=True)}
    return [{"scope": x["scope"], "name": rec.names(x["scope"]), "done_at": (d := did.get(x["scope"], {})).get("done_at"), "open": on.get(d.get("open")), "next": x is nxt} for x in rows]


def _mixed(qid: str, k: int, n: int) -> list[int]:
    """The order a step's options are shown in: the same every time, whatever order the file has."""
    return random.Random(f"{qid}#{k}").sample(range(n), n)


def guide_of(exam: str, qid: str, how: str, tried: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    """What the page shows beside a guided card. A step's answer comes only once that step has been tried."""
    x, p = _part(exam, qid)
    if not x or not p:
        return None
    steps = []
    for k, (name, st) in enumerate(zip(x["steps"], p["steps"])):
        if isinstance(st, str):
            steps.append({"name": name, "say": st})
        elif how == "last" and k < len(p["steps"]) - 1:
            steps.append({"name": name, "ask": st["ask"], "say": st["say"]})
        else:
            order = _mixed(qid, k, len(st["options"]))
            steps.append({"name": name, "ask": st["ask"], "options": [st["options"][i] for i in order]} | ({"given": order.index(tried[k]["given"]), "answer": order.index(st["answer"]), "say": st["say"]} if k in tried else {}))
    return {"how": how, "idea": x["idea"], "steps": steps}


def tried_steps(con: Any, sid: str) -> dict[int, dict[int, dict[str, Any]]]:
    out: dict[int, dict[int, dict[str, Any]]] = defaultdict(dict)
    for r in con.execute("SELECT item, given FROM study_tries WHERE kind = 'step' AND round = ? ORDER BY id", (sid,)):
        pos, k = map(int, r["item"].split("#")[1:])
        out[pos].setdefault(k, {"given": int(r["given"])})
    return out


def check_step(rec: Record, sid: str, pos: int, k: int, given: int) -> dict[str, Any]:
    c = rec.con.execute("SELECT question_id, guide FROM cards WHERE set_id = ? AND pos = ? AND guide IS NOT NULL", (sid, pos)).fetchone()
    x, p = _part(rec.pack.id, c["question_id"]) if c else (None, None)
    if not x or not p or p is x["worked"] or not 0 <= k < len(p["steps"]) or not 0 <= given < len(p["steps"][k]["options"]):
        raise ApiError(404, "That step is not here.")
    given = _mixed(c["question_id"], k, len(p["steps"][k]["options"]))[given]
    item = f"{c['question_id']}#{pos}#{k}"
    if not rec.con.execute("SELECT 1 FROM study_tries WHERE kind = 'step' AND round = ? AND item = ?", (sid, item)).fetchone():
        _try(rec, "step", item, x["scope"], given=given, correct=given == p["steps"][k]["answer"], round_=sid)
    return guide_of(rec.pack.id, c["question_id"], c["guide"], tried_steps(rec.con, sid)[pos])  # type: ignore[return-value]


# ---- build your own ----
def _narrow(rec: Record, scopes: list[str], levels: list[int]) -> Bank:
    bank = copy.copy(sets.bank_of(rec))
    want = {need_scope(rec, s) for s in scopes}
    bank.questions = [q for q in bank.questions if (not want or want & {q.section, q.type, scope_of(q.type, q.subtype)}) and (not levels or q.difficulty in levels)]
    return bank


def _asked(b: dict[str, Any]) -> tuple[list[str], list[int], str]:
    intent = b.get("intent") or "new"
    if intent not in ("new", "redo", "again"):
        raise ApiError(400, "Pick new ones, misses or ones already done.")
    scopes, levels = b.get("scopes") or [], b.get("levels") or []
    if not isinstance(scopes, list) or not isinstance(levels, list) or not all(x in (1, 2, 3, 4) for x in levels):
        raise ApiError(400, "Pick topics, and levels from 1 to 4.")
    return scopes[:80], [int(x) for x in levels], intent


def _pool(b: dict[str, Any], intent: str) -> str:
    return "test" if b.get("timed") and intent == "new" else intent             # a timed set may use the ones kept for the clock


def build_count(rec: Record, b: dict[str, Any]) -> dict[str, Any]:
    scopes, levels, intent = _asked(b)
    every, pool = _narrow(rec, [], levels), _pool(b, intent)
    by: dict[str, set[str]] = defaultdict(set)
    for q in every.questions:
        if every.fits(q, pool):
            for s in (q.type, scope_of(q.type, q.subtype)):
                by[s].add(q.family)
    n = _narrow(rec, scopes, levels).count(None, pool) if pool != "test" else sum(map(len, _whole(rec, scopes, levels)))
    ask = sets.whole_number(b.get("n"), "How many", 1, 60, 10)
    deal = min(ask, n) if pool != "test" else len(shape.some(sets.bank_of(rec), _whole(rec, scopes, levels), ask, "count"))      # passages come whole, so it may not be what was asked
    return {"n": n, "deal": deal, "by": {s: len(f) for s, f in by.items()}}


def _whole(rec: Record, scopes: list[str], levels: list[int]) -> list[shape.Unit]:
    """New ones for a clock: a passage comes whole when any of its questions fits what was asked for."""
    want, bank = {q.id for q in _narrow(rec, scopes, levels).questions}, sets.bank_of(rec)
    return [u for s in rec.pack.sections for u in shape.units(bank, s["id"]) if any(q.id in want for q in u)]


def build(rec: Record, b: dict[str, Any], factor: float) -> dict[str, Any]:
    """A set from any mix of topics, levels and states, with the test's own pace on the clock if they want it."""
    if old := sets.already(rec.con, b.get("request")):
        return sets.view(rec, old)
    scopes, levels, intent = _asked(b)
    timed, n, bank = bool(b.get("timed")), sets.whole_number(b.get("n"), "How many", 1, 60, 10), _narrow(rec, scopes, levels)
    if timed:
        sets.one_clock(rec.con)
    names = [rec.names(s) or s for s in scopes]
    title = (names[0] if len(names) == 1 else f"{names[0]} and {len(names) - 1} more" if names else "Mixed") + {"new": "", "redo": ", misses", "again": ", again"}[intent] + (", timed" if timed else "")
    seed, pool = str(b.get("request") or secrets.token_hex(4)), _pool(b, intent)
    qs = shape.some(bank, _whole(rec, scopes, levels), n, seed) if pool == "test" else bank.choose(None, pool, n, seed, rec.stakes, rec.level)
    n = len(qs) if timed and qs else n                      # passages come whole, so a few under is what was meant
    if not qs:
        return sets.nothing(rec, title, scopes[0] if len(scopes) == 1 else None, intent, n, sets.ladder(rec, sets.bank_of(rec), scopes[0] if len(scopes) == 1 else None, intent))
    rec.con.executemany("DELETE FROM sets WHERE id IN (SELECT x.set_id FROM sections x JOIN cards c ON c.set_id = x.set_id WHERE x.state = 'ready' AND c.family = ?)", [(q.family,) for q in qs])
    sid = save_set(rec.con, bank, qs, title=title, scope=scopes[0] if len(scopes) == 1 else None, intent=intent, asked=n, request=b.get("request"), timed=timed)
    rec.con.execute("UPDATE sets SET way = 'build' WHERE id = ?", (sid,))
    if timed:
        forms, pace = sets.form_ids(rec), {s["id"]: [b["minutes"] * 60 / b["questions"] for b in s["blocks"] if b.get("form")] for s in rec.pack.sections}
        secs = sum(pace[q.section][0] if q.id in forms and pace[q.section] else rec.pack.section_budget_seconds(q.section) for q in qs)       # a simulation gets a simulation's time
        main = Counter(q.section for q in qs).most_common(1)[0][0]
        rec.con.execute("INSERT INTO sections(id, set_id, section, name, seconds) VALUES (?,?,?,?,?)", (sid, sid, main, title.removesuffix(", timed"), round(secs * factor)))
    return sets.view(rec, sid)


# ---- a full test of our own ----
def _test_bank(rec: Record) -> Bank:
    """Without the questions lessons teach with, so a lesson never uses one up. Where a section would run short, it gets as many of them back as it needs."""
    bank = sets.bank_of(rec)
    taught = {i for x in ways.pack_of(rec.pack.id)["lessons"] for i in ways.taught(x)}
    need: Counter[str] = Counter()
    for p in shape.test_parts(rec.pack):
        need[p["section"]["id"]] += p["block"]["questions"] + (20 if p.get("unscored") else 0)        # the extra one may be of either kind
    for sec, n in need.items():
        fams = sorted({q.family for q in bank.pool(sec, "test") if q.id in taught})
        spare = max(0, bank.count(sec, "test") - n)
        bank.held |= set(fams[:spare])
    return bank


def test_offer(rec: Record, bank: Bank | None = None) -> dict[str, Any]:
    """Can a whole test be built from questions never met? `short` says which section runs out. It deals one to find out, so it cannot promise what is not there."""
    dealt = _dealt(rec, "offer", bank or _filling(rec))
    short: dict[str, dict[str, Any]] = {}
    lacking = {p["block"]["name"] for p, _, full in dealt if not full}
    for p, qs, _ in dealt:
        s, b = p["section"], p["block"]
        if b["name"] in lacking:
            row = short.setdefault(b["name"], {"name": b["name"], "left": 0, "need": 0, "of": (b.get("shape") or {}).get("says")})
            row["left"], row["need"] = row["left"] + len(qs), row["need"] + b["questions"]
    plan = rec.pack.full_test or {}
    return {"sections": len(dealt), "questions": sum(p["block"]["questions"] for p, _, _ in dealt), "minutes": sum(p["block"]["minutes"] for p, _, _ in dealt), "short": list(short.values()),
            "breaks": plan.get("breaks") or [], "says": plan.get("says")}


def test_needs(rec: Record) -> Counter[str]:
    """How many new questions of each topic a whole test takes. Empty when one cannot be built."""
    dealt = _dealt(rec, "offer", _filling(rec))
    return Counter(q.type for _, qs, _ in dealt for q in qs) if all(full for *_, full in dealt) else Counter()


def _filling(rec: Record) -> Bank:
    """The bank a full test comes from. When holding back what lessons use leaves too few whole passages, the lessons give way."""
    kept = _test_bank(rec)
    return kept if all(full for *_, full in _dealt(rec, "offer", kept)) else sets.bank_of(rec)


def _dealt(rec: Record, seed: str, bank: Bank) -> list[tuple[dict[str, Any], list[Q], bool]]:
    """Every section of a full test, each from what the ones before it left."""
    bank, out = copy.copy(bank), []
    bank.held = set(bank.held)
    for k, p in enumerate(shape.test_parts(rec.pack, seed)):
        qs, full = shape.fill(bank, p["section"]["id"], p["block"], f"{seed}{k}")
        bank.held |= {q.family for q in qs}
        out.append((p, qs, full))
    return out


def build_test(rec: Record, request: str) -> dict[str, Any]:
    old = rec.con.execute("SELECT result_json FROM requests WHERE id = ?", (request,)).fetchone()
    if old:
        return json.loads(old[0])
    if short := test_offer(rec)["short"]:
        x = short[0]
        raise ApiError(409, f"A full test needs {x['need']} new {x['name']} questions, with every passage whole. There are {x['left']}.", f"{rec.pack.official_step} in Sources.")
    bank = _filling(rec)
    tries = (_dealt(rec, f"{request}-{t}-", bank) for t in range(20))
    dealt = next((d for d in tries if all(full for *_, full in d)), None) or _dealt(rec, "offer", bank)      # the offer's own deal is full
    tid, out = "own-" + secrets.token_hex(5), []
    seen: Counter[str] = Counter()
    many = Counter(p["block"]["name"] for p, _, _ in dealt)
    for k, (p, qs, _) in enumerate(dealt):
        b = p["block"]
        seen[b["name"]] += 1
        out.append({"id": f"p{k + 1}", "section": p["section"]["id"], "name": b["name"] if many[b["name"]] == 1 else f"{b['name']} {seen[b['name']]}", "minutes": round(b["minutes"] * len(qs) / b["questions"]), "question_ids": [q.id for q in qs]}
                   | ({"unscored": True} if p.get("unscored") else {}))
    n = rec.con.execute("SELECT count(*) FROM tests WHERE exam_id = ? AND id LIKE 'own-%'", (rec.pack.id,)).fetchone()[0]
    rec.con.execute("INSERT INTO tests(id, exam_id, name, sections_json, reserve, created_at) VALUES (?,?,?,?,0,?)", (tid, rec.pack.id, f"Full test {n + 1}", json.dumps(out), iso_utc(rec.now)))
    rec.con.execute("INSERT INTO requests(id, result_json, at) VALUES (?,?,?)", (request, json.dumps({"id": tid}), iso_utc(rec.now)))
    return {"id": tid}


def test_out(rec: Record, t: Any) -> dict[str, Any]:
    """One whole test. A section keeps its first result: a second run is of questions already seen, so it is told apart as `again`."""
    runs: dict[str, list[Any]] = defaultdict(list)
    for r in rec.con.execute("SELECT x.test_section, x.set_id, x.started_at, x.state, (SELECT sum(a.correct) FROM answers a WHERE a.set_id = x.set_id AND a.mode != 'blind') AS got FROM sections x"
                             " WHERE x.test_id = ? AND x.state != 'ready' ORDER BY x.started_at", (t["id"],)):
        runs[r["test_section"]].append(r)
    parts, out = json.loads(t["sections_json"]), []
    src = rec.con.execute("SELECT source_json, origin FROM questions WHERE id = ?", (next((q for p in parts for q in p["question_ids"]), ""),)).fetchone()
    for p in parts:
        mine = runs[p["id"]]
        later = next((r for r in reversed(mine[1:]) if r["state"] == "done"), None)
        out.append({"id": p["id"], "section": p["section"], "name": p["name"], "minutes": p["minutes"], "questions": len(p["question_ids"]), "taken_at": mine[0]["started_at"] if mine else None,
                    "right": (mine[0]["got"] or 0) if mine and mine[0]["state"] == "done" else None, "again": {"at": later["started_at"], "right": later["got"] or 0} if later else None,
                    "open": next((r["set_id"] for r in mine if r["state"] != "done"), None)}
                   | ({"sims": {k: v for k, v in x.items() if k != "each"}} if mine and mine[0]["state"] == "done" and (x := sets.by_row(rec.con, mine[0]["set_id"])) else {}))
    if out and all(p["right"] is not None for p in out):            # the test never says which one did not count. After the last one, we do
        for p, x in zip(parts, out):
            if p.get("unscored"):
                x["unscored"] = True
    return {"id": t["id"], "name": t["name"], "source": json.loads(src[0]) | {"origin": src[1]} if src else {"name": t["name"], "origin": "official"}, "ours": t["id"].startswith("own-"),
            "sections": out, "score": library.score(rec.con, t["id"]), "sims_share": (rec.pack.full_test or {}).get("sims_share")}


def drop_test(rec: Record, tid: str) -> None:
    if not tid.startswith("own-") or rec.con.execute("SELECT 1 FROM sections WHERE test_id = ? AND state != 'ready'", (tid,)).fetchone():
        raise ApiError(409, "This test has been started, so it stays.")
    rec.con.execute("DELETE FROM sets WHERE id IN (SELECT set_id FROM sections WHERE test_id = ?)", (tid,))
    rec.con.execute("DELETE FROM tests WHERE id = ?", (tid,))


# ---- which ways, and how each stands ----
def offers(rec: Record) -> Callable[[str], list[dict[str, Any]]]:
    """scope -> the two or three ways that suit it, best first, then what else there is, marked `also`. Reads the record once."""
    d, st = ways.pack_of(rec.pack.id), _states(rec)
    ids = [p["question"] for x in d["lessons"] for p in (x["worked"], *x["faded"])]
    taught = {scope_of(*r) for r in rec.con.execute(f"SELECT type, subtype FROM questions WHERE id IN ({','.join('?' * len(ids))})", ids)}       # the kinds a lesson works through
    did, costs = lessons_done(rec), lesson_costs(rec)
    bests = {s["scope"]: best(rec, s["scope"]) for s in d["spots"]}

    asked = {r[0] for r in rec.con.execute("SELECT DISTINCT type FROM questions WHERE exam_id = ? AND playable = 1 AND retired_at IS NULL", (rec.pack.id,))}      # an outline has none to time

    def of(scope: str) -> list[dict[str, Any]]:
        t = type_of(rec, scope)
        if not t:
            return []
        out: list[dict[str, Any]] = []
        suits = d["ways"].get(t["id"]) or ["timed", "tutor"]
        for w in (*suits, *(x for x in ways.WAYS if x not in suits)):
            if w == "cards" and (cs := cards_of(rec, scope, st)):
                out.append({"way": w, "cards": tally_cards(cs)})
            elif w == "lesson" and (x := next_lesson(rec, scope, did, costs) if scope == t["id"] else ways.nearest(d["lessons"], rec.pack, scope)):
                out.append({"way": w, "scope": x["scope"], "done_at": did.get(x["scope"], {}).get("done_at")} | ({"of": rec.names(x["scope"])} if scope != x["scope"] else {}))
            elif w == "spot" and (x := _spot(rec, scope, bests)):
                out.append({"way": w, "scope": x["scope"], "best": bests[x["scope"]]} | ({"of": rec.names(x["scope"])} if x["scope"] not in (scope, t["id"]) else {}))
            elif w == "tutor" or w == "timed" and t["id"] in asked:
                out.append({"way": w})
            if (w not in suits or out and w == "lesson" and scope != t["id"] and out[-1].get("scope") == t["id"] and scope not in taught) and out and out[-1]["way"] == w:
                out[-1]["also"] = True
        return out
    return of


def summary(rec: Record) -> dict[str, Any]:
    """Cards due and what was done each day, for any page that counts work."""
    days: dict[str, dict[str, int]] = defaultdict(lambda: {"card": 0, "spot": 0, "step": 0, "right": 0})
    for r in rec.con.execute("SELECT kind, correct, at FROM study_tries WHERE exam_id = ? AND at >= ?", (rec.pack.id, iso_utc(rec.now - timedelta(days=90)))):
        d = days[rec.day(r["at"]).isoformat()]
        d[r["kind"]] += 1
        d["right"] += r["correct"] or 0
    return {"cards": tally_cards(cards_of(rec, None)), "days": [{"date": k, **v} for k, v in sorted(days.items())]}


# ---- a topic's page ----
def topic_page(rec: Record, scope: str, topic: dict[str, Any]) -> dict[str, Any]:
    """Every question here with where it stands. A new one is listed by kind and level only: reading it would use it up."""
    bank, misses, t = sets.bank_of(rec), rec.misses, type_of(rec, scope)
    mine = lambda s, ty, sub: scope in (s, ty, scope_of(ty, sub))  # noqa: E731
    last: dict[str, dict[str, Any]] = {}
    for r in rec.rows:
        if mine(r["section"], r["qtype"], r["subtype"]):
            last[r["family"]] = r
    pick: dict[str, Q] = {}
    for q in bank.questions:
        if mine(q.section, q.type, q.subtype) and (q.family not in pick or q.id == (last.get(q.family) or {}).get("question_id") or q.family not in last and q.id in bank.seen):
            pick[q.family] = q
    text = {r["id"]: r for r in rec.con.execute("SELECT q.id, q.stem, q.origin, p.title FROM questions q LEFT JOIN passages p ON p.id = q.passage_id WHERE q.exam_id = ? AND q.playable = 1", (rec.pack.id,))}
    qs = []
    for f, q in pick.items():
        a, m, met = last.get(f), misses.get(f), bank.met.get(f)
        state = ("due" if m and m["state"] == "due" else "missed" if m and m["state"] == "resting" else "right" if a["correct"] else "missed") if a else "seen" if met else "open" if f in bank.held else "saved" if q.test in bank.kept else "timed" if f in bank.timed_only else "new"
        hide = not met or f in bank.held
        x = text.get(q.id)
        stem = " ".join((x["stem"] or "").replace("*", "").split()) if x and not hide else None
        qs.append({"id": q.id, "scope": scope_of(q.type, q.subtype), "name": rec.names(scope_of(q.type, q.subtype)) or rec.names(q.type) or "", "level": q.difficulty, "state": state,
                   "title": stem and (stem[:110] + "…" if len(stem) > 111 else stem), "passage": x["title"] if x and not hide else None, "official": bool(x and x["origin"] == "official"),
                   "at": (a and a["answered_at"]) or (met and met.at), "seconds": a and a["seconds"], "timed": bool(a and a["clock"] == "section"), "helped": bool(a and a["aided"]), "answer_id": m["id"] if a and m and m["state"] != "closed" else None})
    looks = [r for r in rec.dated if r["first_sight"] and not r["aided"] and mine(r["section"], r["qtype"], r["subtype"])]
    causes = Counter(r[0] for r in rec.con.execute("SELECT r.cause FROM reviews r JOIN answers a ON a.id = r.answer_id JOIN questions q ON q.id = a.question_id WHERE a.exam_id = ? AND a.correct = 0 AND r.cause IS NOT NULL AND r.cause != 'unsure'"
                                                 " AND ? IN (q.section, q.type, q.type || '.' || COALESCE(q.subtype, ''))", (rec.pack.id, scope)))
    up = t and scope != t["id"] and t
    meta = up and next((u for u in t["subtypes"] if f"{t['id']}.{u['id']}" == scope), None)
    lesson = ways.nearest(ways.pack_of(rec.pack.id)["lessons"], rec.pack, scope)
    secs = sorted(r["seconds"] for r in looks[-50:] if r["seconds"])
    return {"topic": topic, "lessons": lesson_rows(rec, scope), "about": (meta or {}).get("about") or (lesson or {}).get("idea"), "method": (lesson or {}).get("steps") or [],
            "parent": {"scope": up["id"], "name": up["name"]} if up else None, "section_name": rec.pack.section_by_id[rec.names.section[scope]]["name"],
            "siblings": [{"scope": f"{up['id']}.{u['id']}", "name": u["name"]} for u in up["subtypes"]] if up else [], "questions": qs,
            "looks": [{"at": r["answered_at"], "correct": r["correct"], "seconds": r["seconds"], "timed": r["clock"] == "section"} for r in looks[-120:]],
            "pace": {"yours": secs[len(secs) // 2], "test": round(rec.pack.section_budget_seconds(rec.names.section[scope]))} if len(secs) >= 5 else None,
            "traps": [{"cause": c, "label": study.cause_label(rec, c), "n": n} for c, n in causes.most_common(4)],
            "trap_cards": [{"front": c["front"], "back": c["back"]} for c in cards_of(rec, scope) if c["kind"] == "trap"][:3]}
