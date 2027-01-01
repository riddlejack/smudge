"""What the tutor and the connectors can do. Each takes (store, **args) and returns JSON. Neither lane writes its own SQL for study records.

    screen    what is open now
    search    questions met, misses, notes, words and past chats
    read      one question, miss, note or word. The key stays out until it is answered, and while a redo is due
    progress  the record in a few lines, with counts and "not enough yet"
    act       words, sets, answers, notes, a log, or "something is wrong"

Raises ApiError(message, fix) in words a person can read. While a clock runs every tool but `progress` refuses with code `timed`.
"""
from __future__ import annotations

from typing import Any, Callable

from smudge import make, sets, study
from smudge.look import look
from smudge.api.http import ApiError
from smudge.record import Record
from smudge.store import Store

DOES = ("words", "set", "answer", "note", "forget", "cause", "log", "report", "like")


def _open(store: Store) -> Any:
    if sets.tutor_off(store):
        raise ApiError(409, "A timed section is running. The tutor is off until it ends.", code="timed")
    return sets.opened(store)


def _slim(q: dict[str, Any]) -> dict[str, Any]:
    p = q["passage"]
    keep = {k: q[k] for k in ("id", "topic_name", "difficulty", "directions", "stem", "choices", "figure") if q[k] and not (k == "difficulty" and q.get("difficulty_basis") == "none")}
    kind = q["response"]["kind"]
    if kind != "one":
        keep["response"] = q["response"]
    if p:
        keep["passage"] = "\n\n".join(x for x in (p["title"], p["body"], *(f"{b['label']}: {b['body']}" for b in p["parts"])) if x)
    return keep


def _page(rec: Record, qid: str) -> dict[str, Any]:
    p = study.question_page(rec, qid)
    out = _slim(p["question"]) | {"tries": [{k: h[k] for k in ("at", "given", "correct", "seconds") if h[k] is not None} for h in p["history"]]}
    if p["hidden"]:
        out["key"] = {"not_tried": "Hidden. Not answered yet: help with the first step, do not give the answer.",
                      "redo_due": "Hidden. A redo is due: they should try it again before seeing the answer."}[p["hidden"]]
    elif p["reveal"]:
        r = p["reveal"]
        out |= {"key": study.key_words(r["key"]), "explanation": r["explanation"], "key_from": r["key_origin"].get("detail")}
    if p["notes"]:
        out["notes"] = [n["text"] for n in p["notes"][:5]]
    return out


def screen(store: Store, question_id: str | None = None, set_id: str | None = None, pos: int | None = None, **_: Any) -> dict[str, Any]:
    """Pass what the page last said with useScreen. With nothing: the open sets."""
    with _open(store) as rec:
        if set_id:
            cards = rec.con.execute("SELECT question_id FROM cards WHERE set_id = ? ORDER BY pos", (set_id,)).fetchall()
            left = next((s for s in sets.open_sets(rec, every=True) if s["id"] == set_id), None)
            if pos is not None and 0 <= int(pos) < len(cards):
                question_id = question_id or cards[int(pos)][0]
            return {"set": left or {"id": set_id, "left": 0}, "question": _page(rec, question_id) if question_id else None}
        return {"question": _page(rec, question_id)} if question_id else {"open_sets": sets.open_sets(rec)}


def search(store: Store, query: str = "", kind: str | None = None, limit: int = 8, **_: Any) -> dict[str, Any]:
    """kind: question, miss, note, word, chat. Only questions the student has met: finding a new one would spoil it."""
    words = [w for w in str(query).split() if w][:6]
    n = max(1, min(20, int(limit)))
    like = [f"%{w}%" for w in words]

    def match(*cols: str) -> tuple[str, list[str]]:
        return " AND ".join(f"({' OR '.join(f'{c} LIKE ?' for c in cols)})" for _ in words) or "1", [x for w in like for x in [w] * len(cols)]

    hits: list[dict[str, Any]] = []
    with _open(store) as rec:
        exam = rec.pack.id
        if kind in (None, "question", "miss"):
            where, args = match("q.stem", "q.type", "q.subtype", "p.body")
            miss = "AND EXISTS (SELECT 1 FROM answers w WHERE w.question_id = q.id AND w.correct = 0)" if kind == "miss" else ""
            for r in rec.con.execute(f"SELECT q.id, q.stem, q.type, q.subtype, max(a.answered_at) at, sum(a.correct = 0) wrong FROM answers a JOIN questions q ON q.id = a.question_id LEFT JOIN passages p"
                                     f" ON p.id = q.passage_id WHERE a.exam_id = ? {miss} AND {where} GROUP BY q.id ORDER BY at DESC LIMIT ?", (exam, *args, n)):
                hits.append({"kind": "question", "id": r["id"], "topic": rec.names(f"{r['type']}.{r['subtype']}") or rec.names(r["type"]), "text": " ".join((r["stem"] or "").split())[:140], "at": r["at"], "times_wrong": r["wrong"]})
        if kind in (None, "note"):
            where, args = match("text")
            hits += [{"kind": "note", "id": r["id"], "text": r["text"][:300], "by": r["by"], "at": r["created_at"]} for r in
                     rec.con.execute(f"SELECT * FROM notes WHERE deleted_at IS NULL AND {where} ORDER BY created_at DESC LIMIT ?", (*args, n))]
        if kind in (None, "word"):
            where, args = match("word", "meaning", "list")
            hits += [{"kind": "word", "id": r["id"], "text": f"{r['word']}: {r['meaning'] or 'no meaning yet'}", "state": ("new", "learning", "known")[r["stage"]]} for r in
                     rec.con.execute(f"SELECT * FROM words WHERE exam_id = ? AND hidden_at IS NULL AND {where} ORDER BY stage DESC, rank LIMIT ?", (exam, *args, n))]
        if kind == "chat" or kind is None and words:
            where, args = match("json_extract(e.ev_json, '$.text')", "json_extract(e.ev_json, '$.delta')", "c.title")
            hits += [{"kind": "chat", "id": r["id"], "text": r["title"], "at": r["updated_at"]} for r in
                     rec.con.execute(f"SELECT DISTINCT c.id, c.title, c.updated_at FROM chats c LEFT JOIN chat_events e ON e.thread_id = c.id WHERE {where} ORDER BY c.updated_at DESC LIMIT ?", (*args, n))]
    return {"found": hits[: n * 2]}


def read(store: Store, id: str = "", **_: Any) -> dict[str, Any]:
    """A question id, a miss (answer) id, a note id or a word id."""
    with _open(store) as rec:
        con = rec.con
        if con.execute("SELECT 1 FROM questions WHERE id = ?", (id,)).fetchone():
            return _page(rec, id)
        if a := con.execute("SELECT question_id FROM answers WHERE id = ?", (id,)).fetchone():
            return _page(rec, a[0])
        if con.execute("SELECT 1 FROM notes WHERE id = ? AND deleted_at IS NULL", (id,)).fetchone():
            return study.one_note(rec, id)
        if w := con.execute("SELECT * FROM words WHERE id = ?", (id,)).fetchone():
            return study.word_out(w)
    raise ApiError(404, "Nothing here has that id.", "Use search to find it.")


def progress(store: Store, scope: str | None = None, deep: bool = False, **_: Any) -> dict[str, Any]:
    with sets.opened(store) as rec:
        if scope and not rec.names(scope):
            raise ApiError(404, "That topic is not in this test.", "Topics: " + ", ".join(t["id"] for t in rec.pack.types))
        out = study.about(rec, scope)
        if deep:
            found = look(rec)
            out["look"] = found | {"findings": [{k: v for k, v in f.items() if k != "ids"} for f in found["findings"]]}
        return out


def _link(set_id: str | None) -> dict[str, str]:
    """A set made in the chat has to be one press away."""
    return {"end_your_reply_with": f"[Start the set](/set/{set_id})"} if set_id else {}


def act(store: Store, do: str = "", by: str = "tutor", thread_id: str | None = None, request: str | None = None, **a: Any) -> dict[str, Any]:
    """do=words {words, list?} · set {intent?, scope?, n?, ids?} · answer {set_id, pos, given, seconds?} · note {text, kind?, question_id?, topic?} · forget {id}
    cause {id, cause?, note?} · log {answers} · report {text, question_id?} · like {question_id}"""
    if do not in DOES:
        raise ApiError(400, f"`do` is one of {', '.join(DOES)}.")
    if do == "log":
        from smudge.importer import log
        with _open(store) as rec:
            return log(rec, a.get("answers") or [])
    with _open(store) as rec:
        if do == "words":
            r = study.add_words(rec, a.get("words") or [], a.get("list"), origin="chat")
            return {"added": r["added"], "already": r["already"]}
        if do == "set":
            s = sets.start(rec, intent=a.get("intent") or ("pick" if a.get("ids") else "new"), scope=a.get("scope"), n=a.get("n") or 10, ids=a.get("ids"), request=request, by=by)
            return {"set_id": s["id"] or None, "title": s["title"], "questions": [c["question"]["id"] for c in s["cards"]], "short": s["short"], "next": s["next"], **_link(s["id"])}
        if do == "answer":
            return sets.answer(rec, str(a.get("set_id")), pos=int(a.get("pos") or 0), given=a.get("given"), seconds=a.get("seconds"), confidence=a.get("confidence"), request=request)
        if do == "note":
            return study.add_note(rec, a.get("text"), a.get("kind") or "learned", by, question_id=a.get("question_id"), answer_id=a.get("answer_id"), topic=a.get("topic"), thread_id=thread_id)
        if do == "forget":
            study.one_note(rec, str(a.get("id")))
            rec.con.execute("UPDATE notes SET text = '', deleted_at = ? WHERE id = ?", (rec.now.isoformat(), a.get("id")))
            return {"ok": True}
        if do == "cause":
            return study.set_cause(rec, str(a.get("id")), {k: a[k] for k in ("cause", "note") if k in a}, by=by)
        if do == "report":
            return study.add_feedback(rec, "question" if a.get("question_id") else "app", a.get("text"), a.get("question_id"), by=by, thread_id=thread_id)
        qid, tap = str(a.get("question_id")), request or make.secrets_id()
        if found := study.like(rec, qid, tap):
            return {"set_id": found["id"], "questions": [c["question"]["id"] for c in found["cards"]], **_link(found["id"])}
    it = store.get_item(qid)
    return {"job": make.start(store, f"{it['type']}.{it['subtype']}" if it["subtype"] else it["type"], 1, tap, like=it)}


def change(store: Store, say: str, css: str = "", js: str = "", replaces: str | None = None) -> dict[str, Any]:
    """A change to the app itself, asked for by the student. Kept as a draft: nothing runs until they press Try it."""
    if sets.tutor_off(store):
        raise ApiError(409, "A timed section is running. The tutor is off until it ends.", code="timed")
    from smudge import mine
    if not css.strip() and not js.strip():
        return {"map": mine.MAP, "open": mine.seen(store), "kept": [{"id": v["id"], "say": v["say"], "css": v["css"], "js": v["js"]} for v in mine.live(store)]}
    v = mine.draft(store, say, css, js, replaces)
    return {"change": v["id"], "say": v["say"], "state": "draft", "next": "Tell them to press Try it. Then they keep it or undo it."}


TOOLS: dict[str, Callable[..., dict[str, Any]]] = {"screen": screen, "search": search, "read": read, "progress": progress, "act": act, "change": change}
