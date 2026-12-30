"""Sets of cards: dealt once, answered, closed. A timed section is a set with a server clock.

Untimed: an answer is final and checked at once. Timed: picks are drafts until the section and its blind review are done, then every answer goes on record
together. Until then nothing that says right or wrong leaves here, not even through Review or Progress, because it is not written down yet.
"""
from __future__ import annotations

import json
import secrets
import sqlite3
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from typing import Any, Iterator

from smudge import beneath, items, placement, shape
from smudge.api.http import ApiError
from smudge.contract import iso_utc
from smudge.deal import Bank, Q, save_set
from smudge.exams import load_exam
from smudge.record import Record
from smudge.store import Store

INTENTS = ("new", "redo", "again", "variant", "first", "pick", "level")
BLIND_ENDS = timedelta(hours=24)            # a blind review left open goes on record after a day
LEAST_TIMED = 5                             # fewer than this is not a section
RUSHED = 120                                # seconds. An answer given with less than this left was rushed
MISSING: Any = object()                     # `given` was not sent: only the time is saved


@contextmanager
def opened(store: Store, now: datetime | None = None) -> Iterator[Record]:
    """The student's record inside one write transaction, clocks settled. For anything that deals, answers or reads a set."""
    with store.transaction() as con:
        if not con.execute("SELECT 1 FROM profile").fetchone():
            raise ApiError(409, "Pick your test first.", code="no_profile")
        rec = Record.of(store, con, now)
        settle(con, rec.now)
        yield rec


def whole_number(v: Any, name: str, lo: int, hi: int, default: int = 0) -> int:
    """A number from the page, kept in range. Anything that is not one is refused in words, not with a crash."""
    if v is None or v == "":
        return default
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError, OverflowError):
        raise ApiError(400, f"{name} must be a number.") from None


def bank_of(rec: Record) -> Bank:
    bank = Bank(rec.con, rec.pack, rec.now, rec.profile.get("test_date"))
    if (m := _module("quant")) and m.has(rec.pack.id):
        bank.endless = {t.family for t in m.templates(rec.pack.id)}
    bank.fixed = {f for f, m in rec.misses.items() if m["state"] in ("closed", "clock")}         # one right without the clock has nothing to redo
    ready = {s["id"]: shape.usable(bank, s) for s in rec.pack.sections}
    bank.timed_only = bank.keep_for_timed({t for t, c in rec.cells.items() if c.get("timed_points")}, set().union(*ready.values()))
    for s in rec.pack.sections:                                 # drills leave the passages of one real section alone, or a few of them would open every passage there is
        for b in s["blocks"][:1]:
            if any("sets" in p for p in shape.parts_of(b)) and (got := shape.fill(bank, s["id"], b, "keep"))[1] and _again(bank, s["id"], b, got[0]):
                bank.timed_only |= {q.family for q in got[0] if q.passage}
    for s in rec.pack.sections:                                 # kept for a section that cannot be dealt any more: let go, or nobody ever gets them
        if len(ready[s["id"]]) < 3 * max(b["questions"] for b in s["blocks"]) and not can_time(rec, bank, s):
            bank.timed_only -= {q.family for q in bank.questions if q.section == s["id"]}
    return bank


def _again(bank: Bank, section: str, block: dict[str, Any], used: list[Q]) -> bool:
    """Whether half as much again is left beside these. Otherwise holding them back would shut most of the section to drills and lessons."""
    here = {q.family for q in bank.questions if q.section == section and bank.fits(q, "new")}
    return len(here) - len({q.family for q in used} & here) >= len(used) / 2


def can_time(rec: Record, bank: Bank, section: dict[str, Any]) -> bool:
    """Whether any block of this section still has enough new questions to be dealt. The same fill start_section goes by."""
    ready = shape.units(bank, section["id"])
    return any(len(shape.fill(bank, section["id"], b, "", ready)[0]) >= min(LEAST_TIMED, b["questions"]) for b in section["blocks"])


def _module(name: str) -> Any:
    try:
        return import_module(f"smudge.{name}")
    except ImportError:
        return None


def offer(rec: Record, scope: str, known: set[str] | None = None) -> str | None:
    """'instant' or 'ai' when new questions can be made here now. Maths is offered only while it has ideas that are not in the bank already."""
    got = maker(rec.names.section[scope], scope, rec.pack.id)
    if got and got[1] == "instant" and hasattr(got[0], "available"):
        known = known if known is not None else {r[0] for r in rec.con.execute("SELECT id FROM families WHERE exam_id = ?", (rec.pack.id,))}
        return "instant" if got[0].available(rec.pack.id, scope, known) else None
    return got and got[1]


def written(rec: Record, qs: list[Q]) -> list[Q]:
    """Turn each `make:` placeholder into a real question with new numbers. One that cannot be made is left out."""
    out, store_put = [], Store.put_item
    for q in qs:
        if not q.id.startswith("make:"):
            out.append(q)
            continue
        old = Store.row_item(rec.con.execute("SELECT * FROM questions WHERE id = ?", (q.id[5:],)).fetchone())
        ids = {r[0] for r in rec.con.execute("SELECT id FROM questions WHERE family = ?", (q.family,))}
        for it in _module("quant").make(rec.pack.id, q.type, 1, ids, like=old):
            if it["family"] == q.family and it["id"] not in ids and not items.check_item(it, rec.pack):
                store_put(None, rec.con, it)                # type: ignore[arg-type]
                out.append(replace(q, id=it["id"]))
    return out


def maker(section: str, scope: str | None = None, exam: str = "") -> tuple[Any, str] | None:
    """(module, 'instant' or 'ai') that can write new questions here, or None."""
    for name, kind in (("quant", "instant"), ("verbal", "ai")):
        m = _module(name)
        can = getattr(m, "can_make", None)
        if hasattr(m, "make") and (can(exam, scope or section) if can else (section in ("quant", "math", "di")) == (name == "quant")):
            return m, kind
    return None


# ---- what a card shows ----
def questions(con: sqlite3.Connection, ids: list[str], names: Any) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    """id -> (what the page may see, the whole item with its key)."""
    marks = ",".join("?" * len(ids))
    rows = [Store.row_item(r) for r in con.execute(f"SELECT * FROM questions WHERE id IN ({marks})", ids)]
    pids = [r["passage"] for r in rows if r["passage"]]
    ps = {r["id"]: {"id": r["id"], "kind": r["kind"], "title": r["title"], "body": r["body"], "parts": json.loads(r["parts_json"]), "figure": json.loads(r["figure_json"] or "null"),
                    "source": json.loads(r["source_json"])} for r in con.execute(f"SELECT * FROM passages WHERE id IN ({','.join('?' * len(pids))})", pids)}
    out = {}
    for it in rows:
        q = {k: it[k] for k in ("id", "exam", "section", "type", "subtype", "difficulty", "difficulty_basis", "response", "directions", "stem", "focus", "figure", "choices", "source")}
        q |= {"stem": it["stem"] or "", "passage": ps.get(it["passage"]), "topic_name": names(f"{it['type']}.{it['subtype']}") or names(it["type"]) or it["type"]}
        if {it["type"], f"{it['type']}.{it['subtype']}"} & predicts(it["exam"]):
            q["predict"] = True
        out[it["id"]] = (q, it)
    return out


@lru_cache(maxsize=64)
def predicts(exam: str) -> frozenset[str]:
    """The topics where the choices wait until the student has said what they expect: the exam's own predict.json."""
    f = Path(__file__).parent / "data" / "exams" / exam / "predict.json"
    return frozenset(json.loads(f.read_text(encoding="utf-8"))) if f.is_file() else frozenset()


def reveal(it: dict[str, Any]) -> dict[str, Any]:
    r = items.reveal(it)
    return {k: r[k] for k in ("key", "explanation", "key_origin")}


def section_of(con: sqlite3.Connection, sid: str) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM sections WHERE set_id = ?", (sid,)).fetchone()


def under_way(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM sections WHERE state IN ('running', 'blind')").fetchall()


def one_clock(con: sqlite3.Connection) -> None:
    """Only one clock runs at a time, in any exam. The refusal names the one that does and says where it is."""
    r = con.execute("SELECT x.set_id, x.name, s.exam_id FROM sections x JOIN sets s ON s.id = x.set_id WHERE x.state = 'running'").fetchone()
    if r:
        exam = load_exam(r["exam_id"]).name
        raise ApiError(409, f"{r['name']} ({exam}) is still running.", "Finish it first.", code="timed", to=f"/set/{r['set_id']}", exam=r["exam_id"])


def in_timed_work(con: sqlite3.Connection, qid: str) -> bool:
    """In a section that is not finished, so nothing about its answer may be shown."""
    return bool(con.execute("SELECT 1 FROM cards c JOIN sections x ON x.set_id = c.set_id WHERE c.question_id = ? AND x.state IN ('running', 'blind')", (qid,)).fetchone())


def tutor_off(store: Store) -> bool:
    """True while a clock runs. The chat answers 409 `timed`."""
    with store.transaction() as con:
        settle(con, datetime.now(timezone.utc))
        return bool(con.execute("SELECT 1 FROM sections WHERE state = 'running'").fetchone())


def mark_revealed(store: Store, qid: str) -> None:
    """The tutor gave the answer away, so the question is not new any more."""
    with store.connect() as con:
        con.execute("INSERT INTO exposures(family, question_id, passage_id, at, kind) SELECT family, id, passage_id, ?, 'revealed' FROM questions WHERE id = ?", (iso_utc(datetime.now(timezone.utc)), qid))


def mark_aided(store: Store, qid: str) -> None:
    """The tutor helped on this question before it was answered, so its answer will not count as the student's own."""
    with store.connect() as con:
        con.execute("UPDATE cards SET aided = 1 WHERE question_id = ? AND answer_id IS NULL AND set_id IN (SELECT id FROM sets WHERE closed_at IS NULL)", (qid,))


# ---- the clock ----
def settle(con: sqlite3.Connection, now: datetime) -> None:
    """Move on every section whose time is up, whoever asks and whenever. Time up means blind review: keys stay hidden until that ends."""
    con.execute("DELETE FROM sets WHERE opened_at < ? AND id IN (SELECT set_id FROM sections WHERE state = 'ready')", (iso_utc(now - BLIND_ENDS),))
    for x in under_way(con):
        if x["state"] == "running" and x["deadline_at"] <= iso_utc(now):
            con.execute("UPDATE sections SET state = 'blind', ended_at = deadline_at WHERE id = ?", (x["id"],))
        elif x["state"] == "blind" and x["ended_at"] <= iso_utc(now - BLIND_ENDS):
            _record(con, x, now)


def _record(con: sqlite3.Connection, x: sqlite3.Row, now: datetime) -> None:
    """The section is over: write every answer, blind ones apart, and close the set."""
    s = con.execute("SELECT * FROM sets WHERE id = ?", (x["set_id"],)).fetchone()
    start, end = x["started_at"], x["ended_at"] or iso_utc(now)
    for c in con.execute("SELECT * FROM cards WHERE set_id = ? ORDER BY pos", (s["id"],)).fetchall():
        first, blind = json.loads(c["draft_json"] or "null"), json.loads(c["blind_json"] or "null")
        for d, mode, col in ((first, "full_test" if x["test_id"] else "section", "answer_id"), (blind, "blind", "blind_answer_id")):
            if d and not items.is_blank(d["given"]):
                _write(con, s, c, d["given"], d["at"], c["seconds"] if mode != "blind" else None, mode, clock="section" if mode != "blind" else "untimed", aid=d["id"],
                       confidence=d.get("confidence"), col=col, start=start, end=end, test=x["test_id"])
    con.execute("UPDATE sections SET state = 'done', ended_at = COALESCE(ended_at, ?), done_at = ? WHERE id = ?", (end, iso_utc(now), x["id"]))
    con.execute("UPDATE sets SET closed_at = ? WHERE id = ?", (iso_utc(now), s["id"]))


def _write(con: sqlite3.Connection, s: sqlite3.Row, c: sqlite3.Row, given: Any, at: str, seconds: int | None, mode: str | None, *, clock: str, aid: str, confidence: str | None,
           request: str | None = None, col: str = "answer_id", start: str | None = None, end: str | None = None, test: str | None = None) -> tuple[bool | None, dict[str, bool]]:
    it = Store.row_item(con.execute("SELECT * FROM questions WHERE id = ?", (c["question_id"],)).fetchone())
    ok, parts = items.grade(it, given)
    before = con.execute("SELECT max(question_id = ?), count(*) FROM exposures WHERE family = ? AND (set_id IS NULL OR set_id != ?)", (it["id"], c["family"], s["id"])).fetchone()
    con.execute(
        "INSERT INTO answers(id, question_id, family, exam_id, set_id, session_id, answered_at, given_json, correct, parts_json, seconds, clock, mode, first_sight, aided, confidence,"
        " struck_json, source, request, section_position, platform_test_id, session_started_at, session_ended_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'app',?,?,?,?,?)",
        (aid, it["id"], c["family"], s["exam_id"], s["id"], s["id"], at, json.dumps(given), None if ok is None else int(ok), json.dumps(parts), seconds, clock,
         mode or ("replay" if before[0] else "drill"), int(not before[1]), c["aided"], confidence, c["struck_json"], request, c["pos"], test, start, end))
    con.execute(f"UPDATE cards SET {col} = ?, shown_at = COALESCE(shown_at, ?) WHERE set_id = ? AND pos = ?", (aid, at, s["id"], c["pos"]))
    con.execute("INSERT INTO exposures(family, question_id, passage_id, set_id, at, kind, correct) VALUES (?,?,?,?,?,'answered',?)",
                (c["family"], it["id"], it["passage"], s["id"], at, None if ok is None or mode == "blind" else int(ok)))
    return ok, parts


# ---- reading a set ----
def get_set(con: sqlite3.Connection, sid: str) -> sqlite3.Row:
    s = con.execute("SELECT * FROM sets WHERE id = ?", (sid,)).fetchone()
    if not s:
        raise ApiError(404, "That set is not here any more.", "Start a new one from Practice.")
    return s


def section_out(rec: Record, x: sqlite3.Row) -> dict[str, Any]:
    return {"id": x["id"], "section": x["section"], "name": x["name"], "state": x["state"], "seconds": x["seconds"], "now": rec.now.isoformat(timespec="milliseconds"),
            "deadline_at": x["deadline_at"], "tools": (rec.pack.section_by_id.get(x["section"]) or {}).get("tools") or [], "real": real_of(rec, x)}


def real_of(rec: Record, x: sqlite3.Row) -> dict[str, Any] | None:
    """What the real section holds, for one that copies it. Not for a set they built, nor for an official test, which is the real thing."""
    meta = rec.pack.section_by_id.get(x["section"])
    if not meta or x["test_id"] and not x["test_id"].startswith("own-") or rec.con.execute("SELECT way FROM sets WHERE id = ?", (x["set_id"],)).fetchone()[0] == "build":
        return None
    b = max((b for b in meta["blocks"] if b["name"] in x["name"]), key=lambda b: len(b["name"]), default=None)
    return b and {"questions": b["questions"], "minutes": b["minutes"], "says": (b.get("shape") or {}).get("says"), "unlike": meta.get("unlike") or [], "full": bool(x["whole"])}


def next_part(rec: Record, x: sqlite3.Row | None) -> dict[str, Any] | None:
    """The next section of the same test, not taken yet."""
    t = x and x["test_id"] and rec.con.execute("SELECT * FROM tests WHERE id = ?", (x["test_id"],)).fetchone()
    if not t:
        return None
    began = {r[0] for r in rec.con.execute("SELECT test_section FROM sections WHERE test_id = ? AND state != 'ready'", (t["id"],))}
    parts = json.loads(t["sections_json"])
    p = next((p for p in parts if p["id"] not in began), None)
    return p and {"break": shape.break_after(rec.pack, len(began), len(parts)), "test_id": t["id"], "test_section": p["id"], "section": p["section"], "name": p["name"], "minutes": p["minutes"], "test": t["name"]}


def by_row(con: sqlite3.Connection, sid: str) -> dict[str, Any] | None:
    """The simulations of one set, marked row by row as the real test does. `credit` is in simulations: four rows of six right is 0.67. A row left blank earns nothing. None when it has none."""
    rows = con.execute("SELECT c.pos, q.key_json, a.parts_json FROM cards c JOIN questions q ON q.id = c.question_id LEFT JOIN answers a ON a.id = c.answer_id"
                       " WHERE c.set_id = ? AND json_extract(q.response_json, '$.kind') = 'form' ORDER BY c.pos", (sid,)).fetchall()
    each = {r["pos"]: (sum(map(bool, json.loads(r["parts_json"] or "{}").values())), len(json.loads(r["key_json"]))) for r in rows}
    return {"n": len(each), "right": sum(k for k, _ in each.values()), "of": sum(n for _, n in each.values()), "credit": round(sum(k / n for k, n in each.values()), 4), "each": each} if each else None


def next_simulation(rec: Record, bank: Bank) -> dict[str, Any] | None:
    """The easiest simulation not met yet, and how many are left. What our own full test needs is kept for it until that test is built."""
    ids = form_ids(rec)
    new = [q for q in bank.questions if q.id in ids and bank.fits(q, "test")]
    built = rec.con.execute("SELECT 1 FROM tests WHERE exam_id = ? AND id LIKE 'own-%'", (rec.pack.id,)).fetchone()
    keep = 0 if built or not rec.pack.full_test else sum(b["questions"] for s in rec.pack.sections for b in s["blocks"] if b.get("form"))
    left = max(0, len(new) - keep)
    return {"left": left, "next": min(new, key=lambda q: (q.difficulty or 9, q.id)).id if left else None} if ids else None


def whole_test(rec: Record, x: sqlite3.Row | None) -> dict[str, Any] | None:
    """Every section together, once the last one is done. First tries only."""
    from smudge import ways_run
    t = x and x["test_id"] and rec.con.execute("SELECT * FROM tests WHERE id = ?", (x["test_id"],)).fetchone()
    out = ways_run.test_out(rec, t) if t else None
    return out if out and all(p["right"] is not None for p in out["sections"]) else None


def view(rec: Record, sid: str, nxt: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    from smudge import ways_run                     # it deals through this module
    con, s = rec.con, get_set(rec.con, sid)
    x = section_of(con, sid)
    hide = bool(x) and x["state"] != "done"
    cards = con.execute("SELECT * FROM cards WHERE set_id = ? ORDER BY pos", (sid,)).fetchall()
    qs = questions(con, [c["question_id"] for c in cards], rec.names)
    given = {r["id"]: r for r in con.execute("SELECT id, given_json, correct, parts_json FROM answers WHERE set_id = ?", (sid,))}
    met: dict[str, sqlite3.Row] = {}                # met before this card was on screen here: worked out now, so a card dealt last week still tells the truth
    for r in con.execute("SELECT c.pos, e.at, e.correct, (e.question_id = c.question_id OR c.family NOT LIKE 't:%') AS same FROM cards c JOIN exposures e ON e.family = c.family AND (e.set_id IS NULL OR e.set_id != c.set_id)"
                         " WHERE c.set_id = ? AND e.at <= COALESCE(c.shown_at, '9') ORDER BY same, e.at, e.id", (sid,)):
        met[r["pos"]] = r
    read = {r[0] for r in con.execute("SELECT DISTINCT passage_id FROM exposures WHERE passage_id IN (SELECT q.passage_id FROM cards c JOIN questions q ON q.id = c.question_id"
                                      " WHERE c.set_id = ?) AND (set_id IS NULL OR set_id != ?)", (sid, sid))}
    out, steps = [], ways_run.tried_steps(con, sid) if s["way"] == "lesson" else {}
    for c in cards:
        q, it = qs[c["question_id"]]
        a, b, m = given.get(c["answer_id"]), json.loads(c["blind_json"] or "null"), met.get(c["pos"])
        draft = json.loads(c["draft_json"] or "null")
        pick = json.loads(a["given_json"]) if a else draft and draft["given"]
        done = bool(a or c["revealed_at"] or draft and not items.is_blank(draft["given"]))
        open_ = not hide and bool(a or c["revealed_at"] or x)
        card = {"pos": c["pos"], "question": q, "state": "answered" if done else "shown" if c["shown_at"] else "waiting",
                "met": {"at": m["at"], "correct": None if m["correct"] is None else bool(m["correct"]), "same": bool(m["same"])} if m else None, "passage_met": it["passage"] in read, "given": pick,
                "correct": None if hide or not a or a["correct"] is None else bool(a["correct"]), "parts": json.loads(a["parts_json"] or "{}") if open_ and a and not hide else {}, "reveal": reveal(it) if open_ else None, "flagged": bool(c["flagged"]),
                "struck": json.loads(c["struck_json"]), "marks": json.loads(c["marks_json"]), "seconds": c["seconds"]}
        if a and open_:
            card["answer_id"] = a["id"]
        if not x and not done and c["typed_json"]:
            card["given"] = json.loads(c["typed_json"])      # picked or typed and not checked yet
        if c["guide"] and (g := ways_run.guide_of(s["exam_id"], q["id"], c["guide"], steps.get(c["pos"], {}))):
            card["guide"] = g
        if b and x and x["state"] in ("blind", "done"):
            card["blind_given"] = b["given"]
        out.append(card)
    return {"id": sid, "title": s["title"], "scope": s["scope"], "intent": s["intent"], "way": s["way"], "opened_at": s["opened_at"], "closed_at": s["closed_at"], "cards": out,
            "short": max(0, s["asked"] - len(cards)), "next": nxt or [], "section": section_out(rec, x) if x else None}


def nothing(rec: Record, title: str, scope: str | None, intent: str, n: int, nxt: list[dict[str, Any]]) -> dict[str, Any]:
    return {"id": "", "title": title, "scope": scope, "intent": intent, "opened_at": iso_utc(rec.now), "closed_at": None, "cards": [], "short": n, "next": nxt, "section": None}


def ladder(rec: Record, bank: Bank, scope: str | None, intent: str) -> list[dict[str, Any]]:
    return bank.ladder(scope, intent, rec.names, bool(scope and offer(rec, scope)))


def open_sets(rec: Record, every: bool = False) -> list[dict[str, Any]]:
    """Sets to go on with. Not a single question from the tutor or `One like this`: it waits where it was asked for, and is new again in a day."""
    return [{"id": r["id"], "title": r["title"], "left": r["left"], "total": r["total"], "opened_at": r["opened_at"], "timed": bool(r["timed"])} for r in rec.con.execute(
        'SELECT s.id, s.title, s.opened_at, s.timed, count(*) total, sum(c.answer_id IS NULL AND c.revealed_at IS NULL AND c.draft_json IS NULL) AS "left" FROM sets s JOIN cards c ON c.set_id = s.id'
        " WHERE s.closed_at IS NULL AND s.exam_id = ? AND s.id NOT IN (SELECT set_id FROM sections WHERE state = 'ready') GROUP BY s.id HAVING count(*) > 1 OR s.timed OR s.intent = 'redo' OR ? ORDER BY s.opened_at DESC", (rec.pack.id, every))]


# ---- starting ----
def already(con: sqlite3.Connection, request: str | None) -> str | None:
    r = con.execute("SELECT id FROM sets WHERE request = ?", (request,)).fetchone() if request else None
    return r and r[0]


def form_ids(rec: Record) -> set[str]:
    """Simulations: many rows on one set of documents, a quarter of an hour each."""
    return {r[0] for r in rec.con.execute("SELECT id FROM questions WHERE exam_id = ? AND json_extract(response_json, '$.kind') = 'form'", (rec.pack.id,))}


def start(rec: Record, *, intent: str, scope: str | None = None, n: int = 10, ids: list[str] | None = None, request: str | None = None, by: str = "page") -> dict[str, Any]:
    if old := already(rec.con, request):
        return view(rec, old)
    if intent not in INTENTS:
        raise ApiError(400, "That kind of set does not exist.")
    if scope and (not isinstance(scope, str) or not rec.names(scope)):
        raise ApiError(404, "That topic is not in this test.", "Pick one from Practice.")
    if ids is not None and (not isinstance(ids, list) or not all(isinstance(i, str) for i in ids)):
        raise ApiError(400, "Say which questions, by id.")
    n, bank, name = whole_number(n, "How many", 1, 60, 10), bank_of(rec), rec.names(scope) if scope else "Mixed"
    title = {"new": name, "redo": f"Redo, {name}" if scope else "Redo", "again": f"{name}, again", "variant": f"{name}, new numbers", "first": "First set", "level": f"Level check, {name}", "pick": "Picked for you"}[intent]
    if intent == "pick":
        by_id = {q.id: q for q in bank.questions}
        qs = [by_id[i] for i in dict.fromkeys(ids or []) if i in by_id and by_id[i].family not in bank.saved and not in_timed_work(rec.con, i)][:60]
        n = len(ids or [])
        title = "Simulation" if len(qs) == 1 and qs[0].id in form_ids(rec) else title
    elif intent == "level":                             # five that show where to start in one section
        if scope not in rec.pack.section_by_id:
            raise ApiError(400, "Pick a section to check.")
        qs = placement.deal(bank, scope, n := placement.QUESTIONS, request or scope, {q.id for q in bank.questions} - form_ids(rec))
        intent = "first"
    elif intent == "first":
        qs, secs = [], [s for s in rec.pack.sections if not s.get("optional") and bank.count(s["id"])]
        whole = sum(s["scored_questions_per_test"] * s["seconds_per_question"] for s in secs)
        short = {q.id for q in bank.questions} - form_ids(rec)
        for s in secs:                                  # 15 minutes in the test's own mix, no long passage or simulation eating it
            qs += placement.deal(bank, s["id"], max(3, round(900 * s["scored_questions_per_test"] / whole)), request or s["id"], short)       # it doubles as a check of each section's level
        n = len(qs)
    else:
        qs = written(rec, bank.choose(scope, intent, n, request or secrets.token_hex(4), rec.stakes, rec.level))
    # a section opened and never started keeps nothing back: it goes when another set takes one of its questions
    rec.con.executemany("DELETE FROM sets WHERE id IN (SELECT x.set_id FROM sections x JOIN cards c ON c.set_id = x.set_id WHERE x.state = 'ready' AND c.family = ?)", [(q.family,) for q in qs])
    bank.held |= {q.family for q in qs}                 # what is offered next is on top of this set
    nxt = ladder(rec, bank, scope, intent) if len(qs) < n or not qs else []
    if not qs:
        return nothing(rec, title, scope, intent, n, nxt)
    return view(rec, save_set(rec.con, bank, qs, title=title, scope=scope, intent=intent, asked=n, request=request, by=by), nxt)


def start_section(rec: Record, *, section: str, factor: float, test_id: str | None = None, test_section: str | None = None, request: str | None = None) -> dict[str, Any]:
    if old := already(rec.con, request):
        return view(rec, old)
    one_clock(rec.con)
    con, meta, bank = rec.con, rec.pack.section_by_id.get(section), bank_of(rec)
    if test_id:
        t = con.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
        part = next((p for p in json.loads(t["sections_json"]) if p["id"] == test_section), None) if t else None
        if not part:
            raise ApiError(404, "That test section is not here.", "Get the test again in Sources.")
        section, asked, minutes, name = part["section"], len(part["question_ids"]), part["minutes"], f"{t['name']}, {part['name']}"
        fam = dict(con.execute(f"SELECT id, family FROM questions WHERE id IN ({','.join('?' * asked)})", part["question_ids"]))
        qs = [Q(i, fam[i], None, section, "", None, 2, test_id) for i in part["question_ids"] if i in fam]
        seconds, full = minutes * 60, test_id.startswith("own-")
    else:
        if not meta:
            raise ApiError(404, "That section is not in this test.")
        done = con.execute("SELECT count(*) FROM sections x JOIN sets s ON s.id = x.set_id WHERE x.section = ? AND s.exam_id = ? AND x.test_id IS NULL AND x.state != 'ready'"
                           " AND s.way IS NOT 'build'",
                           (section, rec.pack.id)).fetchone()[0]
        blocks, seed, ready = meta["blocks"], request or secrets.token_hex(4), shape.units(bank, section)
        for turn in range(len(blocks)):                             # the next block, or the first after it that still has questions
            block = blocks[(done + turn) % len(blocks)]
            asked, name = block["questions"], f"Timed {block['name']}"
            qs, full = shape.fill(bank, section, block, seed, ready)
            if len(qs) >= min(LEAST_TIMED, asked):
                break
        seconds = block["minutes"] * 60 * len(qs) / asked           # a short section keeps the test's pace
    if len(qs) < (1 if test_id else min(LEAST_TIMED, asked)):
        return nothing(rec, name, section, "test", asked, ladder(rec, bank, section, "test"))
    bank.held |= {q.family for q in qs}
    con.execute("DELETE FROM sets WHERE id IN (SELECT set_id FROM sections WHERE state = 'ready')")            # opened and never started
    sid = save_set(con, bank, qs, title=name, scope=section, intent="test", asked=asked, request=request, timed=True)
    con.execute("INSERT INTO sections(id, set_id, section, name, test_id, test_section, seconds, whole) VALUES (?,?,?,?,?,?,?,?)",
                (sid, sid, section, name, test_id, test_section, round(seconds * factor), int(full)))
    return view(rec, sid, ladder(rec, bank, section, "new") if len(qs) < asked else [])


def the_section(con: sqlite3.Connection, xid: str) -> sqlite3.Row:
    x = con.execute("SELECT * FROM sections WHERE id = ?", (xid,)).fetchone()
    if not x:
        raise ApiError(404, "That section is not here any more.", "Start a new one from Practice.")
    return x


def begin(rec: Record, xid: str) -> dict[str, Any]:
    x = the_section(rec.con, xid)
    if x["state"] == "ready":
        one_clock(rec.con)
        rec.con.execute("UPDATE sections SET state = 'running', started_at = ?, deadline_at = ? WHERE id = ?",
                        (iso_utc(rec.now), iso_utc(rec.now + timedelta(seconds=x["seconds"])), xid))
    return section_out(rec, the_section(rec.con, xid))


def finish(rec: Record, xid: str, blind: bool) -> dict[str, Any]:
    x = the_section(rec.con, xid)
    if x["state"] == "ready":
        raise ApiError(409, "This section has not started.")
    if x["state"] == "running":
        rec.con.execute("UPDATE sections SET state = 'blind', ended_at = ? WHERE id = ?", (iso_utc(rec.now), xid))
        x = the_section(rec.con, xid)
    if x["state"] == "blind" and not blind:
        _record(rec.con, x, rec.now)
    return view(rec, x["set_id"])


# ---- while it is open ----
def _card(con: sqlite3.Connection, sid: str, pos: Any) -> sqlite3.Row:
    c = con.execute("SELECT * FROM cards WHERE set_id = ? AND pos = ?", (sid, pos)).fetchone()
    if not c:
        raise ApiError(404, "That card is not in this set.")
    return c


def _left(con: sqlite3.Connection, sid: str) -> int:
    return con.execute("SELECT count(*) FROM cards WHERE set_id = ? AND answer_id IS NULL AND revealed_at IS NULL AND draft_json IS NULL", (sid,)).fetchone()[0]


def shown(rec: Record, sid: str, pos: int) -> None:
    c, at = _card(rec.con, sid, pos), iso_utc(rec.now)
    if c["shown_at"]:
        return
    rec.con.execute("UPDATE cards SET shown_at = ? WHERE set_id = ? AND pos = ?", (at, sid, pos))
    rec.con.execute("INSERT INTO exposures(family, question_id, passage_id, set_id, at, kind) SELECT ?, id, passage_id, ?, ?, 'shown' FROM questions WHERE id = ?",
                    (c["family"], sid, at, c["question_id"]))


def answer(rec: Record, sid: str, *, pos: int, given: Any = MISSING, seconds: Any = 0, confidence: str | None = None, request: str | None = None, clear: bool = False) -> dict[str, Any]:
    """Check an answer, or in a section keep it as a draft. A second tab that only turns pages must not wipe what the first one picked, so a blank changes nothing without `clear`."""
    con, at = rec.con, iso_utc(rec.now)
    s, c, x = get_set(con, sid), _card(con, sid, pos), section_of(con, sid)
    secs = whole_number(seconds, "The time", 0, 7200)
    if confidence not in (None, "sure", "unsure", "guess"):
        raise ApiError(400, "Confidence is sure, unsure or guess.")
    if x and x["state"] != "done":
        if x["state"] == "ready":
            raise ApiError(409, "This section has not started.")
        blind = x["state"] == "blind"
        old = json.loads(c["blind_json" if blind else "draft_json"] or "null")
        kept = given is MISSING or items.is_blank(given) and not clear
        d = old or {"id": None, "given": None} if kept else {"id": (old or {}).get("id") or "a" + secrets.token_hex(8), "given": given, "at": at, "confidence": confidence}
        if blind and kept:
            pass
        elif blind:
            con.execute("UPDATE cards SET blind_json = ? WHERE set_id = ? AND pos = ?", (json.dumps(d), sid, pos))
        else:
            con.execute("UPDATE cards SET draft_json = ?, seconds = max(seconds, ?) WHERE set_id = ? AND pos = ?", (None if items.is_blank(d["given"]) else json.dumps(d), secs, sid, pos))
        return {"saved": True, "answer_id": d["id"], "given": d["given"], "correct": None, "parts": {}, "reveal": None, "left": _left(con, sid)}
    if not x and in_timed_work(con, c["question_id"]):
        raise ApiError(409, "This question is in a timed section you have not finished.", "Finish the section first.", code="timed")
    if not c["answer_id"]:
        if c["revealed_at"] or s["closed_at"]:
            raise ApiError(409, "You have already seen this answer." if c["revealed_at"] else "This set is closed.", "Start a new one from Practice.")
        if given is MISSING or items.is_blank(given):
            raise ApiError(400, "Pick an answer first.")
        secs = max(secs, c["seconds"] or 0)
        _write(con, s, c, given, at, secs, None, clock="untimed", aid="a" + secrets.token_hex(8), confidence=confidence, request=request)
        con.execute("UPDATE cards SET seconds = ? WHERE set_id = ? AND pos = ?", (secs, sid, pos))
        if not _left(con, sid):
            con.execute("UPDATE sets SET closed_at = ? WHERE id = ?", (at, sid))
        c = _card(con, sid, pos)
    a = con.execute("SELECT * FROM answers WHERE id = ?", (c["answer_id"],)).fetchone()
    it = Store.row_item(con.execute("SELECT * FROM questions WHERE id = ?", (c["question_id"],)).fetchone())
    return {"saved": True, "answer_id": a["id"], "given": json.loads(a["given_json"] or "null"), "correct": None if a["correct"] is None else bool(a["correct"]), "parts": json.loads(a["parts_json"]), "reveal": reveal(it), "left": _left(con, sid)}


def give_up(rec: Record, sid: str, pos: int) -> dict[str, Any]:
    con, c, x = rec.con, _card(rec.con, sid, pos), section_of(rec.con, sid)
    if x and x["state"] != "done" or in_timed_work(con, c["question_id"]):
        raise ApiError(409, "Answers stay hidden until the section is done.", code="timed")
    it = Store.row_item(con.execute("SELECT * FROM questions WHERE id = ?", (c["question_id"],)).fetchone())
    if not c["answer_id"] and not c["revealed_at"]:
        at = iso_utc(rec.now)
        con.execute("UPDATE cards SET revealed_at = ?, shown_at = COALESCE(shown_at, ?) WHERE set_id = ? AND pos = ?", (at, at, sid, pos))
        con.execute("INSERT INTO exposures(family, question_id, passage_id, set_id, at, kind) VALUES (?,?,?,?,?,'revealed')", (c["family"], it["id"], it["passage"], sid, at))
        if not _left(con, sid):
            con.execute("UPDATE sets SET closed_at = ? WHERE id = ?", (at, sid))
    return reveal(it)


def patch_card(rec: Record, sid: str, pos: int, b: dict[str, Any]) -> None:
    c = _card(rec.con, sid, pos)
    x = section_of(rec.con, sid)
    if not c["answer_id"] and not c["revealed_at"] and (not x or x["state"] == "running"):
        if "given" in b and not x:
            if len(json.dumps(b["given"])) > 4000:
                raise ApiError(400, "That answer is too long.")
            rec.con.execute("UPDATE cards SET typed_json = ? WHERE set_id = ? AND pos = ?", (None if items.is_blank(b["given"]) else json.dumps(b["given"]), sid, pos))
        if isinstance(b.get("seconds"), (int, float)) and abs(b["seconds"]) < 1e9:
            rec.con.execute("UPDATE cards SET seconds = max(seconds, ?) WHERE set_id = ? AND pos = ?", (max(0, min(7200, int(b["seconds"]))), sid, pos))
    for k, col, kind in (("flagged", "flagged", bool), ("struck", "struck_json", list), ("marks", "marks_json", list)):
        if k in b:
            v = b[k] if b[k] is not None else kind()
            if not isinstance(v, kind) or len(json.dumps(v)) > 20_000:
                raise ApiError(400, "That mark was not readable.")
            rec.con.execute(f"UPDATE cards SET {col} = ? WHERE set_id = ? AND pos = ?", (int(v) if kind is bool else json.dumps(v), sid, pos))


def close(rec: Record, sid: str) -> dict[str, Any]:
    x = section_of(rec.con, sid)
    if x and x["state"] == "ready":
        s = get_set(rec.con, sid)                           # never started: nothing to keep, and its answers stay unseen
        rec.con.execute("DELETE FROM sets WHERE id = ?", (sid,))
        return {"set": {"id": sid, "title": s["title"], "scope": s["scope"], "intent": s["intent"], "closed_at": iso_utc(rec.now)}, "right": 0, "answered": 0, "total": 0, "seconds": 0, "timed": None,
                "topics": [], "cards": [], "more": None, "next": []}
    elif x and x["state"] != "done":
        finish(rec, x["id"], False)
    rec.con.execute("UPDATE sets SET closed_at = COALESCE(closed_at, ?) WHERE id = ?", (iso_utc(rec.now), sid))
    return result(rec, sid)


# ---- the result ----
def result(rec: Record, sid: str) -> dict[str, Any]:
    con, s, x = rec.con, get_set(rec.con, sid), section_of(rec.con, sid)
    if x and x["state"] != "done":
        raise ApiError(409, "Results come after the section is done.", "Finish it first.", code="timed")
    if s["exam_id"] != rec.pack.id:                     # an old link, after switching tests: its topics are not in this one
        raise ApiError(409, f"This result is from the {s['exam_id'].upper()}.", f"Switch to the {s['exam_id'].upper()} in Settings to see it.")
    cards = con.execute("SELECT c.*, q.type, a.correct, a.answered_at AS at, b.correct AS blind FROM cards c JOIN questions q ON q.id = c.question_id LEFT JOIN answers a ON a.id = c.answer_id"
                        " LEFT JOIN answers b ON b.id = c.blind_answer_id WHERE c.set_id = ? ORDER BY c.pos", (sid,)).fetchall()
    yes = lambda v: None if v is None else bool(v)  # noqa: E731
    by: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c in cards:
        if c["correct"] is not None:
            by[c["type"]][0] += c["correct"]
            by[c["type"]][1] += 1
    right, blinded = sum(v[0] for v in by.values()), any(c["blind_answer_id"] for c in cards)
    sims = by_row(con, sid)
    each = sims.pop("each") if sims else {}
    out = [{"pos": c["pos"], "question_id": c["question_id"], "correct": yes(c["correct"]), "seconds": c["seconds"], "flagged": bool(c["flagged"]), "answer_id": c["answer_id"]}
           | ({"blind_correct": yes(c["blind"] if c["blind_answer_id"] else c["correct"])} if blinded else {}) | ({"rows": each[c["pos"]]} if c["pos"] in each else {}) for c in cards]
    timed = None
    if x:
        ends = datetime.fromisoformat(x["deadline_at"]) if x["deadline_at"] else None
        late = lambda at: bool(ends and at) and (ends - datetime.fromisoformat(at)).total_seconds() < RUSHED  # noqa: E731
        timed = {"right": right, "blind_right": sum(bool(c["blind_correct"]) for c in out) if blinded else None, "allowed": x["seconds"], "used": round((datetime.fromisoformat(x["ended_at"]) - datetime.fromisoformat(x["started_at"])).total_seconds()) if x["ended_at"] and x["started_at"] else None, "looked_again": sum(bool(c["blind_answer_id"]) for c in cards),
                 "fixed": sum(c["blind"] == 1 and c["correct"] != 1 for c in cards), "rushed": sum(late(c["at"]) if c["answer_id"] else late(x["ended_at"]) for c in cards)}
    bank, scope = bank_of(rec), s["scope"]
    today = None
    checked = s["intent"] == "first" and s["scope"]
    if s["intent"] == "first" and not checked:          # the first set ends where Today begins
        from smudge.plan import today as plan_today
        today = plan_today(rec)["main"]
        scope = (today.get("start") or {}).get("scope")
    if not scope and by:                                # a mixed set: go on with what went worst
        scope = min(by, key=lambda t: (by[t][0] / by[t][1], -rec.stakes.get(t, 0)))
    left = bank.count(scope)
    n = min(10, left, ((today or {}).get("start") or {}).get("n") or 10)
    name = rec.names(scope) if scope else rec.pack.name
    return {
        "set": {"id": sid, "title": s["title"], "scope": s["scope"], "intent": s["intent"], "way": s["way"], "closed_at": s["closed_at"]}, "right": right, "answered": sum(v[1] for v in by.values()),
        "total": len(cards), "seconds": sum(c["seconds"] for c in cards),
        "timed": timed, "sims": sims,
        "topics": [{"scope": t, "name": rec.names(t) or t, "right": v[0], "answered": v[1]} for t, v in by.items()], "cards": out,
        "more": {"scope": scope or "", "n": n, "left": left, "label": f"{n} more new, {name} ({left} left)"} if left else None, "next": ladder(rec, bank, scope, "new"),
        "under": beneath.offer(rec, bank, {f"{r[0]}.{r[1]}" for r in con.execute("SELECT q.type, q.subtype FROM cards c JOIN questions q ON q.id = c.question_id WHERE c.set_id = ?", (sid,))}),
        "levels": [{"scope": k, "name": rec.names(k), "level": placement.named(rec.start_at[k]), "n": sum(1 for r in rec.rows if r["section"] == k and r["first_sight"] and not r["aided"] and r["difficulty"])}
                   for k in dict.fromkeys(rec.pack.type_by_id[t]["section"] for t in by if t in rec.pack.type_by_id) if k in rec.start_at] if s["intent"] == "first" else [],
        "today": today, "next_part": next_part(rec, x), "test": whole_test(rec, x), "helped": sum(bool(c["aided"] and c["correct"] is not None) for c in cards), "alone": {
            "right": sum(c["correct"] or 0 for c in cards if not c["aided"]), "answered": sum(c["correct"] is not None for c in cards if not c["aided"])},
    }
