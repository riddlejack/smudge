"""Misses, one question's page, words, notes and feedback. The page's routes and the tutor's tools both call these."""
from __future__ import annotations

import json
import secrets
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

from smudge import brand, fsrs, sets
from smudge.api.http import ApiError
from smudge.contract import iso_utc
from smudge.deal import in_scope
from smudge.exams import ExamPackError
from smudge.items import is_blank
from smudge.mastery import RULE
from smudge.record import Record
from smudge.store import answer_text


# ---- misses ----
def _miss(rec: Record, m: dict[str, Any], d: Any) -> dict[str, Any]:
    src = json.loads(d["source_json"] or "{}")
    name = rec.names(f"{m['qtype']}.{m['subtype']}") or rec.names(m["qtype"]) or m["qtype"]
    logged = None if d["playable"] else {"site": src.get("name"), "test": src.get("test"), "section": src.get("section"), "number": src.get("number") or src.get("ref"), "given": study_text(d["given_json"]),
                                         "key": study_text(d["key_json"]), "seconds": m["seconds"]}
    stem = " ".join((d["stem"] or "").split())
    c = d["cause"]
    if logged and not stem:                                 # named by where it is, so it can be found there
        n = logged["number"]
        stem = ", ".join(x for x in (logged["test"], logged["section"] and (f"section {logged['section']}" if len(logged["section"]) < 3 else logged["section"]),
                                     n and (f"question {n}" if n.isdigit() else n)) if x)
    return {"id": m["id"], "logged": logged, "question_id": m["question_id"], "scope": f"{m['qtype']}.{m['subtype']}" if m["subtype"] else m["qtype"], "topic_name": name,
            "title": stem[:89] + "…" if len(stem) > 90 else stem or f"{name}, {src.get('name') or 'logged'}", "missed_at": m["answered_at"], "times": m["times"], "state": m["state"],
            "due_at": m["due_at"], "closed_at": m["closed_at"], "cause": c, "cause_label": cause_label(rec, c), "note": d["note"], "playable": bool(d["playable"] and not d["retired_at"]), "url": src.get("url")}


def cause_label(rec: Record, c: str | None) -> str | None:
    return None if not c else "Cannot tell" if c == "unsure" else (rec.pack.cause_by_id.get(c) or {}).get("label") or c.removeprefix("OTHER:")


_DETAIL = ("SELECT a.id, a.given_json, q.key_json, q.choices_json, q.response_json, q.stem, q.source_json, q.playable, q.retired_at, r.cause, r.note FROM answers a JOIN questions q ON q.id = a.question_id LEFT JOIN reviews r ON r.answer_id = a.id"
           " WHERE a.id IN ({})")


def review(rec: Record, state: str = "due", scope: str | None = None, limit: int = 50, offset: int = 0) -> dict[str, Any]:
    if state not in ("due", "resting", "prove", "clock", "closed", "elsewhere", "all"):
        raise ApiError(400, "Show due, resting, prove, clock, closed, elsewhere or all.")
    every = [m for m in rec.misses.values() if not scope or scope in (m["section"], m["qtype"], f"{m['qtype']}.{m['subtype']}")]
    here = {r[0] for r in rec.con.execute("SELECT id FROM questions WHERE playable = 1 AND retired_at IS NULL AND exam_id = ?", (rec.pack.id,))}
    where = lambda m: m["state"] if m["state"] == "closed" or m["question_id"] in here else "elsewhere"  # noqa: E731
    n = Counter(map(where, every))
    want = [m for m in every if state in ("all", where(m))]
    want.sort(key=lambda m: m["answered_at"], reverse=state not in ("due", "resting"))      # longest rested first; everything else newest first
    page = want[max(0, offset):][:max(1, min(200, limit))]
    details = {r["id"]: r for r in rec.con.execute(_DETAIL.format(",".join("?" * len(page))), [m["id"] for m in page])}
    causes = Counter(r[0] for r in rec.con.execute("SELECT r.cause FROM reviews r JOIN answers a ON a.id = r.answer_id WHERE a.exam_id = ? AND a.correct = 0 AND r.cause IS NOT NULL AND r.cause != 'unsure'", (rec.pack.id,)))
    return {"due": n["due"], "resting": n["resting"], "prove": n["prove"], "closed": n["closed"], "elsewhere": n["elsewhere"], "misses": [_miss(rec, m, details[m["id"]]) for m in page],
            "patterns": [{"cause": c, "label": cause_label(rec, c), "n": k} for c, k in causes.most_common(5)]}


def everything(rec: Record) -> dict[str, Any]:
    """Every answer and every miss, small enough to send whole, so the page can count, filter and open any mark without asking again. No question text and no keys."""
    here = {r[0] for r in rec.con.execute("SELECT id FROM questions WHERE playable = 1 AND retired_at IS NULL AND exam_id = ?", (rec.pack.id,))}
    cause = {r[0]: r[1] for r in rec.con.execute("SELECT r.answer_id, r.cause FROM reviews r JOIN answers a ON a.id = r.answer_id WHERE a.exam_id = ? AND r.cause IS NOT NULL", (rec.pack.id,))}
    scope = lambda r: f"{r['qtype']}.{r['subtype']}" if r["subtype"] else r["qtype"]  # noqa: E731
    bank = sets.bank_of(rec)
    ideas = {m["idea"] for m in rec.misses.values() if m["state"] != "closed"}
    ready = {q.family for q in bank.pool(None, "redo")}
    # a miss whose redo, or whose proof, waits in a set that is open: miss family -> set
    waits = {(rec.aimed.get(f, f) if f not in rec.misses else f): sid for f, sid in rec.con.execute(
        "SELECT c.family, s.id FROM cards c JOIN sets s ON s.id = c.set_id WHERE s.closed_at IS NULL AND s.timed = 0 AND s.exam_id = ? AND c.answer_id IS NULL AND c.revealed_at IS NULL ORDER BY s.opened_at", (rec.pack.id,)) if f in bank.held}
    hidden = {r[0] for r in rec.con.execute("SELECT c.question_id FROM cards c JOIN sections x ON x.set_id = c.set_id WHERE x.state IN ('running', 'blind')")}      # right or wrong is not said before its blind review ends
    return {"answers": [[r["id"], r["question_id"], scope(r), r["day"].isoformat(), int(r["correct"]), r["seconds"], int(r["clock"] == "section"), r["difficulty"], int(r["first_sight"] and not r["aided"]), int(r["undated"])]
                        for r in rec.rows if r["question_id"] not in hidden],
            "misses": [{"id": m["id"], "question_id": m["question_id"], "scope": scope(m), "day": m["day"].isoformat(), "state": m["state"], "closed_on": m["closed_at"] and rec.day(m["closed_at"]).isoformat(),
                        "due_on": m["due_at"] and rec.day(m["due_at"]).isoformat(), "times": m["times"], "cause": cause.get(m["id"]), "here": m["question_id"] in here, "redo": m["state"] == "due" and m["family"] in ready,
                        "set": waits.get(m["family"]) if m["state"] != "closed" else None}
                       for m in rec.misses.values() if m["question_id"] not in hidden],
            "new": {i: bank.count(i) for i in ideas}, "enough": RULE["enough"]}


def _on_sheet(d: Any, hide: bool) -> dict[str, Any]:
    """One answer as an answer sheet shows it: the letters, the ones picked and the right ones. With no letters, both in words."""
    load = lambda c: json.loads(d[c]) if d[c] else None      # noqa: E731
    r, choices, given, key = load("response_json") or {}, load("choices_json") or [], *((None, None) if hide else (load("given_json"), load("key_json")))
    letters, of = [c["id"] for c in choices if len(c["id"]) == 1], lambda v: [v] if isinstance(v, str) else v if isinstance(v, list) else []
    kind = r.get("kind") or "one"
    if kind == "blanks":      # (i) A B C, (ii) D E F, as the test prints them
        slots = [(s["id"], c["id"]) for s in r["slots"] for c in s.get("choices") or []]
        letters, of = [chr(65 + i) for i in range(len(slots))], lambda v: [chr(65 + i) for i, (s, c) in enumerate(slots) if isinstance(v, dict) and v.get(s) == c]
    if kind in ("one", "many", "blanks") and 1 < len(letters) <= 10:
        return {"letters": letters, "given": of(given), "answer": of(key), "said": None}
    plain = lambda v: v.get("value") if isinstance(v, dict) else v      # noqa: E731
    a, b = plain(given), plain(key)
    typed = kind == "number" and isinstance(a, str) and isinstance(b, str)
    return {"letters": [], "given": [], "answer": [], "said": None if not choices and kind == "one" else "Answer hidden" if hide else f"You {a}, answer {b}" if typed else "More than one part"}


def named(rec: Record, ids: list[str]) -> list[dict[str, Any]]:
    """Answers by id, in words: what a mark on a chart stands for."""
    ids = ids[:100]
    rows = {r["id"]: r for r in rec.rows if r["id"] in set(ids)}
    details = {r["id"]: r for r in rec.con.execute(_DETAIL.format(",".join("?" * len(ids))), ids)}
    blank = {"times": 1, "state": None, "due_at": None, "closed_at": None}
    out = []
    for i in ids:
        if (r := rows.get(i)) and not sets.in_timed_work(rec.con, r["question_id"]):
            m = _miss(rec, blank | r | ({"times": k["times"], "state": k["state"], "due_at": k["due_at"], "closed_at": k["closed_at"]} if (k := rec.misses.get(r["family"])) and not r["correct"] else {}), details[i])
            hide = m.get("state") == "due"      # its redo is next, so neither the old answer nor the right one
            out.append(m | {"correct": r["correct"], "seconds": r["seconds"], "timed": r["clock"] == "section", "sheet": _on_sheet(details[i], hide)})
    return out


def prove(rec: Record, ids: list[str], n: int, request: str) -> dict[str, Any]:
    """New questions on the ideas behind these misses, one a miss and the nearest in difficulty: right on a new one is what closes a miss.
    Not for a miss made today: the same day does not count, and the new question would be used up for nothing."""
    if old := sets.already(rec.con, request):
        return sets.view(rec, old)
    bank, want, got = sets.bank_of(rec), set(ids), {}
    line = sorted((m for m in rec.misses.values() if m["id"] in want and m["state"] not in ("closed", "clock") and m["day"] < rec.today), key=lambda m: (not m["subtype"], m["state"] != "prove", m["answered_at"]))      # one with no sub-topic can take any question, so it goes last
    pools = {i: bank.pool(i, "new") for i in {m["idea"] for m in line}}
    for m in line:
        if len(got) < n and (best := min((q for q in pools[m["idea"]] if q.family not in {g.family for g in got.values()}), key=lambda q: (abs(q.difficulty - (m["difficulty"] or 2)), q.id), default=None)):
            got[best.id] = best
            rec.con.execute("INSERT OR REPLACE INTO requests VALUES (?, ?, ?)", (f"prove:{best.family}", m["family"], iso_utc(rec.now)))
    return sets.start(rec, intent="pick", ids=list(got), request=request)


def one_miss(rec: Record, aid: str) -> dict[str, Any]:
    a = rec.con.execute("SELECT family FROM answers WHERE id = ? AND correct = 0", (aid,)).fetchone()
    m = a and rec.misses.get(a[0])
    if not m:
        raise ApiError(404, "That miss is not here any more.", "Go back to Review.")
    return _miss(rec, m, rec.con.execute(_DETAIL.format("?"), (m["id"],)).fetchone())


def set_cause(rec: Record, aid: str, b: dict[str, Any], by: str = "you") -> dict[str, Any]:
    a = rec.con.execute("SELECT q.section, a.correct FROM answers a JOIN questions q ON q.id = a.question_id WHERE a.id = ?", (aid,)).fetchone()
    if not a or a["correct"] != 0:
        raise ApiError(404, "That miss is not here any more.")
    cols: dict[str, Any] = {}
    if "cause" in b:
        c = b["cause"] or None
        try:
            meta = rec.pack.require_cause(c, a["section"]) if c and c != "unsure" else {}
        except ExamPackError:
            raise ApiError(400, "That reason does not fit this question.", "Pick one from the list, or Cannot tell.") from None
        cols |= {"cause": c, "stage": meta.get("stage")}
    if "note" in b:
        cols["note"] = str(b["note"]).strip()[:4000] or None if b["note"] else None
    if cols:
        at = iso_utc(rec.now)
        rec.con.execute("INSERT OR IGNORE INTO reviews(answer_id, by, created_at) VALUES (?, ?, ?)", (aid, by, at))
        rec.con.execute(f"UPDATE reviews SET {', '.join(f'{k} = ?' for k in cols)}, by = ?, updated_at = ? WHERE answer_id = ?", (*cols.values(), by, at, aid))
    return one_miss(rec, aid)


def need_met(rec: Record, qid: str) -> None:
    """Refuse a question the student has not met: reading it anywhere but in a set would use it up without a word on record."""
    r = rec.con.execute("SELECT family FROM questions WHERE id = ?", (qid,)).fetchone()
    if not r:
        raise ApiError(404, "That question is not here any more.")
    con, own = rec.con, r[0].startswith("t:")                 # made with new numbers: having met one is not having met them all
    met = con.execute("SELECT 1 FROM exposures WHERE question_id = ? OR family = ? AND NOT ?", (qid, r[0], own)).fetchone()
    if not met and not con.execute("SELECT 1 FROM cards c LEFT JOIN sections x ON x.set_id = c.set_id WHERE c.question_id = ? AND COALESCE(x.state, '') != 'ready'", (qid,)).fetchone():
        raise ApiError(409, "You have not met this question yet.", "Start it from its topic in Practice.", code="not_met")


def question_page(rec: Record, qid: str) -> dict[str, Any]:
    got = sets.questions(rec.con, [qid], rec.names).get(qid)
    if not got:
        raise ApiError(404, "That question is not here any more.")
    q, it = got
    fam = it["family"]
    rows = rec.con.execute("SELECT id, answered_at, given_json, correct, seconds, clock FROM answers WHERE question_id = ? AND mode != 'blind' ORDER BY answered_at, id", (qid,)).fetchall()
    met = rec.con.execute("SELECT max(kind = 'revealed') FROM exposures WHERE question_id = ?", (qid,)).fetchone()[0]
    playable = it["key"] is not None and it["stem"]
    miss = rec.misses.get(fam) if playable else None
    hidden = "not_tried" if playable and not rows and not met or sets.in_timed_work(rec.con, qid) else "redo_due" if miss and miss["state"] == "due" and miss["question_id"] == qid else None
    return {"question": q, "reveal": None if hidden or it["key"] is None else sets.reveal(it), "hidden": hidden, "notes": notes(rec, question_id=qid),
            "history": [{"answer_id": r["id"], "at": r["answered_at"], "given": None if hidden else json.loads(r["given_json"] or "null"), "correct": None if r["correct"] is None else bool(r["correct"]),
                         "seconds": r["seconds"], "timed": r["clock"] == "section"} for r in rows]}


# ---- words ----
def word_out(r: Any) -> dict[str, Any]:
    return {"id": r["id"], "word": r["word"], "pos": r["pos"], "meaning": r["meaning"], "examples": json.loads(r["examples_json"]), "near": json.loads(r["near_json"]), "list": r["list"],
            "origin": r["origin"], "state": ("new", "learning", "known")[r["stage"]], "due_at": r["due_at"]}


def words(rec: Record, state: str = "", list_: str = "", q: str = "", limit: int = 50, offset: int = 0) -> dict[str, Any]:
    con, exam, now = rec.con, rec.pack.id, iso_utc(rec.now)
    c = con.execute("SELECT sum(stage > 0 AND due_at <= ?), sum(stage = 0), sum(stage = 1), sum(stage = 2) FROM words WHERE exam_id = ? AND hidden_at IS NULL", (now, exam)).fetchone()
    where, args = ["exam_id = ?", "hidden_at IS NULL"], [exam]
    if state == "due":
        where, args = [*where, "stage > 0 AND due_at <= ?"], [*args, now]
    elif state in ("new", "learning", "known"):
        where, args = [*where, "stage = ?"], [*args, ("new", "learning", "known").index(state)]
    if list_:
        where, args = [*where, "list = ?"], [*args, list_]
    if q:
        where, args = [*where, "(word LIKE ? OR meaning LIKE ?)"], [*args, f"{q}%", f"%{q}%"]
    sql = f"FROM words WHERE {' AND '.join(where)}"
    return {"counts": dict(zip(("due", "new", "learning", "known"), (x or 0 for x in c))),
            "lists": [{"name": r[0], "total": r[1], "known": r[2]} for r in con.execute(
                "SELECT list, count(*), sum(stage = 2) FROM words WHERE exam_id = ? AND hidden_at IS NULL AND list IS NOT NULL GROUP BY list ORDER BY min(rank), list", (exam,))],
            "words": [word_out(r) for r in con.execute(f"SELECT * {sql} ORDER BY stage = 0, due_at, rank, word LIMIT ? OFFSET ?", (*args, max(1, min(500, limit)), max(0, offset)))],
            "total": con.execute(f"SELECT count(*) {sql}", args).fetchone()[0]}


def next_words(rec: Record, n: int = 20, list_: str = "") -> list[dict[str, Any]]:
    return [word_out(r) for r in rec.con.execute(
        "SELECT * FROM words WHERE exam_id = ? AND hidden_at IS NULL AND meaning IS NOT NULL AND (? = '' OR list = ?) AND (stage = 0 OR due_at <= ?)"
        " ORDER BY stage = 0, due_at, origin = 'pack', rank, word LIMIT ?", (rec.pack.id, list_, list_, iso_utc(rec.now), max(1, min(200, n))))]


def grade_word(rec: Record, wid: str, grade: str, ms: int | None, request: str | None) -> dict[str, Any]:
    if grade not in ("again", "hard", "good"):
        raise ApiError(400, "Grade is again, hard or good.")
    w = _word(rec, wid)
    if request and rec.con.execute("SELECT 1 FROM word_reviews WHERE request = ?", (request,)).fetchone():
        return word_out(w)
    st = fsrs.review(json.loads(w["fsrs_json"] or "null"), grade, rec.now)
    rec.con.execute("INSERT INTO word_reviews(word_id, at, grade, ms, request) VALUES (?,?,?,?,?)", (wid, iso_utc(rec.now), grade, ms, request))
    rec.con.execute("UPDATE words SET fsrs_json = ?, stage = ?, days = ?, due_at = ?, last_at = ? WHERE id = ?",
                    (json.dumps(st), 2 if fsrs.status(st) == "known" else 1, fsrs.interval(st["s"]), st["due"], st["last"], wid))
    return word_out(_word(rec, wid))


def _word(rec: Record, wid: str) -> Any:
    w = rec.con.execute("SELECT * FROM words WHERE id = ?", (wid,)).fetchone()
    if not w:
        raise ApiError(404, "That word is not here any more.")
    return w


def add_words(rec: Record, new: list[Any], list_: str | None = None, origin: str = "you") -> dict[str, Any]:
    added, already, out = 0, 0, []
    for w in new[:500]:
        w = {"word": w} if isinstance(w, str) else w
        name = " ".join(str(w.get("word") or "").split())[:80]
        if not name:
            continue
        old = rec.con.execute("SELECT * FROM words WHERE exam_id = ? AND lower(word) = ?", (rec.pack.id, name.lower())).fetchone()
        wid = old["id"] if old else f"{rec.pack.id}:{name.lower()}"
        ex = json.dumps([str(e)[:400] for e in w.get("examples") or []][:5])
        if old:
            already += 1            # fill what is missing and bring a hidden one back; what they have learned stays
            rec.con.execute("UPDATE words SET meaning = COALESCE(meaning, ?), examples_json = CASE examples_json WHEN '[]' THEN ? ELSE examples_json END, list = COALESCE(?, list), hidden_at = NULL WHERE id = ?",
                            (w.get("meaning"), ex, list_, wid))
        else:
            added += 1
            rec.con.execute("INSERT INTO words(id, exam_id, word, meaning, examples_json, list, origin, added_at) VALUES (?,?,?,?,?,?,?,?)",
                            (wid, rec.pack.id, name, w.get("meaning"), ex, list_ or "My words", origin, iso_utc(rec.now)))
        out.append(word_out(_word(rec, wid)))
    return {"added": added, "already": already, "words": out}


def patch_word(rec: Record, wid: str, b: dict[str, Any]) -> dict[str, Any]:
    _word(rec, wid)
    cols = {k: str(b[k])[:2000] if b[k] else None for k in ("meaning", "list") if k in b}
    if "examples" in b:
        cols["examples_json"] = json.dumps([str(e)[:400] for e in b["examples"] or []][:10])
    if "hidden" in b:
        cols["hidden_at"] = iso_utc(rec.now) if b["hidden"] else None
    for k, v in cols.items():
        rec.con.execute(f"UPDATE words SET {k} = ? WHERE id = ?", (v, wid))
    return word_out(_word(rec, wid))


# ---- notes and feedback ----
_NOTE = "SELECT id, kind, text, by, question_id, answer_id, topic, thread_id, created_at FROM notes WHERE deleted_at IS NULL"


def notes(rec: Record, kind: str = "", question_id: str = "", scope: str = "", limit: int = 100) -> list[dict[str, Any]]:
    return [dict(r) for r in rec.con.execute(_NOTE + " AND (? = '' OR kind = ?) AND (? = '' OR question_id = ?) AND (? = '' OR topic = ? OR topic LIKE ?) ORDER BY created_at DESC, rowid DESC LIMIT ?",
                                             (kind, kind, question_id, question_id, scope, scope, scope + ".%", max(1, min(500, limit))))]


def add_note(rec: Record, text: str, kind: str = "note", by: str = "you", **link: Any) -> dict[str, Any]:
    text = str(text or "").strip()[:8000]
    if not text:
        raise ApiError(400, "The note is empty.")
    if kind not in ("note", "learned"):
        raise ApiError(400, "A note is a note or something learned.")
    nid = "n" + secrets.token_hex(6)
    rec.con.execute("INSERT INTO notes(id, kind, text, by, question_id, answer_id, topic, thread_id, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (nid, kind, text, by, link.get("question_id"), link.get("answer_id"), link.get("topic"), link.get("thread_id"), iso_utc(rec.now)))
    return one_note(rec, nid)


def one_note(rec: Record, nid: str) -> dict[str, Any]:
    r = rec.con.execute(_NOTE + " AND id = ?", (nid,)).fetchone()
    if not r:
        raise ApiError(404, "That note is not here any more.")
    return dict(r)


def feedback_out(r: Any) -> dict[str, Any]:
    about = f"\n\nQuestion: {r['question_id']}" if r["question_id"] else ""
    title = "Problem with a question" if r["kind"] == "question" else " ".join(r["text"].split())[:70]
    return {"id": r["id"], "kind": r["kind"], "text": r["text"], "question_id": r["question_id"], "created_at": r["created_at"],
            "issue_url": f"{brand.REPO}/issues/new?" + urlencode({"title": title, "body": r["text"] + about})}


def add_feedback(rec: Record, kind: str, text: str, question_id: str | None = None, screen: str | None = None, by: str = "you", thread_id: str | None = None) -> dict[str, Any]:
    if kind not in ("question", "app") or not str(text or "").strip():
        raise ApiError(400, "Say what is wrong.")
    if question_id and not rec.con.execute("SELECT 1 FROM questions WHERE id = ?", (question_id,)).fetchone():
        raise ApiError(404, "That question is not here any more.")
    fid = "f" + secrets.token_hex(6)
    rec.con.execute("INSERT INTO feedback(id, kind, question_id, thread_id, text, screen, by, created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (fid, kind, question_id, thread_id, str(text).strip()[:8000], screen, by, iso_utc(rec.now)))
    return feedback_out(rec.con.execute("SELECT * FROM feedback WHERE id = ?", (fid,)).fetchone())


def like(rec: Record, qid: str, request: str) -> dict[str, Any] | None:
    """One question like this, not met before: same subtype, then new numbers in the same template, then same type. None when it must be made."""
    r = rec.con.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
    if not r:
        raise ApiError(404, "That question is not here any more.")
    if old := sets.already(rec.con, request):
        return sets.view(rec, old)
    bank = sets.bank_of(rec)
    for scope, intent in ((f"{r['type']}.{r['subtype']}" if r["subtype"] else None, "new"), (r["type"], "variant"), (r["type"], "new")):
        pool = [q for q in bank.pool(scope, intent) if q.id != qid and (intent == "new" or q.family == r["family"])] if scope else []
        if best := next(iter(sets.written(rec, sorted(pool, key=lambda q: (abs(q.difficulty - (r["difficulty"] or 2)), q.id))[:1])), None):
            return sets.start(rec, intent="pick", ids=[best.id], request=request)
    return None


def about(rec: Record, scope: str | None) -> dict[str, Any]:
    """The record in a few lines, for a model. Small on purpose."""
    p = rec.progress()
    if scope:
        p["topics"] = [t for t in p["topics"] if scope in (t["scope"], t["section"]) or scope.startswith(t["scope"] + ".")]
    keep = ("scope", "name", "right", "answered", "accuracy", "misses_a_test", "need", "pace", "state", "closes", "open_misses")
    here = {r[0] for r in rec.con.execute("SELECT id FROM questions WHERE playable = 1 AND retired_at IS NULL AND exam_id = ?", (rec.pack.id,))}
    due = Counter(m["state"] if m["question_id"] in here else "elsewhere" for m in rec.misses.values() if in_scope_row(m, scope) and m["state"] != "closed")
    ever = sorted((t for t in p["topics"] if t["all"]["answered"]), key=lambda t: t["all"]["right"] - t["all"]["answered"])
    return {"exam": rec.pack.name, "test_date": rec.profile["test_date"], "days_left": rec.days_left, "goal": rec.profile["target_score"], "answered": p["answered"], "misses_a_test": p["misses_a_test"],
            "answers_needed": p["need"], "misses": {"due": due["due"], "resting": due["resting"], "from_other_sites": due["elsewhere"]}, "rule": p["rule"],
            "rates_use": f"first tries in the last {RULE['window_days']} days: {p['recent']['answered']} of {p['answered']} answers",
            "whole_record": {"most_missed": [f"{t['name']}: {t['all']['answered'] - t['all']['right']} wrong of {t['all']['answered']}" for t in ever[:5]],
                             "by_month": [f"{m['month']}: {m['right']} right of {m['answered']}" for m in (ever[0]["months"] if scope and ever else rec.months.get("", []))]},
            "topics": [{k: t[k] for k in keep if t[k] not in (None, 0)} for t in p["topics"] if t["answered"] or scope][:8], "last_week": p["weeks"][-1:]}


def in_scope_row(m: dict[str, Any], scope: str | None) -> bool:
    return in_scope(type("R", (), {"section": m["section"], "type": m["qtype"], "subtype": m["subtype"]}), scope)


def study_text(raw: str | None) -> str | None:
    return key_words(json.loads(raw)) if raw else None


def key_words(v: Any) -> str | None:
    return None if is_blank(v) else answer_text(v)


def by_day(rec: Record, days: int) -> dict[str, list[int]]:
    """date -> [answered, right] for the last `days` days."""
    from datetime import timedelta
    edge, out = rec.midnight(rec.today - timedelta(days=days - 1)), defaultdict(lambda: [0, 0])
    for r in reversed(rec.dated):
        if r["answered_at"] < edge:
            break
        d = out[rec.day(r["answered_at"]).isoformat()]
        d[0] += 1
        d[1] += r["correct"]
    return out
