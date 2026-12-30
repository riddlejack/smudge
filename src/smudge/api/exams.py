"""Every exam, and adding your own. The work is in own.py; this only maps HTTP to it. Owner: exams."""
from __future__ import annotations

import json
import secrets
import threading
from typing import Any
from urllib.parse import unquote

from smudge import jobs, own, sets
from smudge.api.http import ApiError, Request, Routes
from smudge.exams import ExamPack, ExamPackError, built_in, list_exams, load_exam, shown

routes = Routes()
_drafts: dict[str, dict[str, Any]] = {}         # outlines read but not saved yet. In memory: closing the app forgets them
_lock = threading.Lock()


def _plain(fn: Any) -> Any:
    """A JobError in a route is the student's to fix, so it is a 400 with its own words."""
    try:
        return fn()
    except jobs.JobError as exc:
        raise ApiError(400, exc.message, exc.fix) from None


def _mine(req: Request) -> Any:
    if req.whose == "sample":
        raise ApiError(409, "The made-up student cannot add an exam.", "Go back to your own record first.")
    return req.store


def _ai(req: Request) -> tuple[Any, list[dict[str, str]]]:
    from smudge.api.chat import chat
    c = chat(req)
    pair = own.who(c)
    if not pair:
        raise ApiError(409, "No AI account is ready.", "Sign in to one in Settings, or fill in the outline by hand.", code="no_ai")
    return c, pair


def _draft(req: Request) -> dict[str, Any]:
    d = _drafts.get(req.params["id"])
    if not d:
        raise ApiError(404, "That outline is not here any more.", "Add it again.")
    return d


def _keep(text: str, came_from: str) -> dict[str, Any]:
    if len(text.split()) < 3:
        raise ApiError(400, "There is almost nothing in that outline.", "Paste the list of what the exam covers.")
    did = "o" + secrets.token_hex(6)
    with _lock:
        while len(_drafts) >= 20:
            _drafts.pop(next(iter(_drafts)))
        _drafts[did] = {"id": did, "text": text[:own.MAX_TEXT * 4], "from": came_from}
    return {"id": did, "from": came_from, "words": len(text.split()), "start": text[:1500], "cut": len(text) > own.MAX_TEXT, "outline": own.by_hand(text)}


@routes.get("/api/exams")
def every(req: Request) -> dict[str, Any]:
    return {"exams": rows(req.store)}


def rows(store: Any, packs: list[ExamPack] | None = None) -> list[dict[str, Any]]:
    """What the picker lists. `questions` counts ours and theirs that can be dealt."""
    out = []
    with store.connect() as con:
        # the same question with new numbers is one question, here as everywhere else
        have = dict(con.execute("SELECT exam_id, count(DISTINCT family) FROM questions WHERE playable = 1 AND retired_at IS NULL GROUP BY exam_id"))
        begun = {r[0] for r in con.execute("SELECT DISTINCT exam_id FROM answers UNION SELECT DISTINCT exam_id FROM sets UNION SELECT DISTINCT exam_id FROM scores UNION SELECT exam_id FROM profile WHERE onboarded_at IS NOT NULL")} | {k for k, v in store.get_setting("exam_dates", {}).items() if v.get("test_date")}
    for e in [] if packs is not None else list_exams(store.custom_exams_dir):
        try:
            packs = [*(packs or []), load_exam(e, store.custom_exams_dir)]
        except ExamPackError:
            continue                                                    # one broken file of theirs must not hide the rest
    for p in packs or []:
        c = p.card()
        if p.id in built_in() - shown() - begun and not c["own"]:
            continue
        out.append({"id": p.id, "name": p.name, "full_name": p.full_name, "questions": have.get(p.id, 0), "year": (c["edition"] or {}).get("year"), **{k: c[k] for k in ("group", "family", "aliases", "status")}, "own": bool(c["own"]), "begun": p.id in begun})
    return out


@routes.get("/api/exams/:id")
def one(req: Request) -> dict[str, Any]:
    try:
        p = load_exam(req.params["id"], req.store.custom_exams_dir)
    except ExamPackError:
        raise ApiError(404, "That test is not one we know.") from None
    with req.store.connect() as con:
        got = {r[0]: r[1] for r in con.execute("SELECT type, count(DISTINCT family) FROM questions WHERE exam_id = ? AND playable = 1 AND retired_at IS NULL GROUP BY type", (p.id,))}
        cards = con.execute("SELECT count(*) FROM words WHERE exam_id = ? AND hidden_at IS NULL", (p.id,)).fetchone()[0]
    return p.to_public_dict() | {"sources": p.sources_md, "counts": got, "cards": cards}


@routes.post("/api/exams/outline")
def outline(req: Request) -> dict[str, Any]:
    _mine(req)
    b = req.json()
    if b.get("url"):
        return _plain(lambda: _keep(own.from_link(str(b["url"])), str(b["url"])[:300]))
    return _keep(own.tidy(str(b.get("text") or "")), "pasted text")


@routes.post("/api/exams/outline/file", upload=True)
def outline_file(req: Request) -> dict[str, Any]:
    _mine(req)
    name = unquote(req.headers.get("X-Filename") or "") or "a file"
    return _plain(lambda: _keep(own.from_file(req.body, name), name[:120]))


@routes.post("/api/exams/outline/:id/map")
def map_(req: Request) -> dict[str, Any]:
    """Their AI reads the outline into areas. Code then clears any number the outline does not hold."""
    d, name = _draft(req), str(req.json().get("name") or "").strip()[:60]
    c, pair = _ai(req)

    def work(job: jobs.Job) -> dict[str, Any]:
        job.step(note=f"{pair[0]['name']} is reading the outline")
        got, notes = own.ai_map(c, pair[0], name, d["text"])
        d["made_by"] = pair[0]["name"]
        return {"outline": got, "notes": notes, "made_by": pair[0]["name"]}
    return {"job": jobs.start(_mine(req), "exam-map", work)}


@routes.post("/api/exams/outline/:id/save")
def save(req: Request) -> dict[str, Any]:
    d, b = _draft(req), req.json()
    p = _plain(lambda: own.save(_mine(req), b.get("outline") or {}, d["text"], d["from"], d.get("made_by") if b.get("by_ai") else None))
    return next(x for x in rows(req.store, [p]))


@routes.post("/api/exams/:id/write")
def write(req: Request) -> dict[str, Any]:
    """Cards and questions from their AI, each solved blind by a second one (or a fresh chat) before it is kept."""
    store, b = _mine(req), req.json()
    p = _plain(lambda: own.may_write(store, req.params["id"]))
    c, pair = _ai(req)
    only = b.get("type")
    if only and only not in p.type_by_id:
        raise ApiError(400, "That area is not in this exam.")
    n = max(5, min(120, int(b["n"]) if str(b.get("n") or "").isdigit() else 40))
    request = str(b.get("request") or secrets.token_hex(8))
    with store.connect() as con:
        if old := con.execute("SELECT result_json FROM requests WHERE id = ?", (request,)).fetchone():
            return {"job": json.loads(old[0])}
        if con.execute("SELECT 1 FROM jobs WHERE kind = 'exam-write' AND state = 'running'").fetchone():
            raise ApiError(409, "Questions are being written already.", "Wait for them to finish.")
    if sets.tutor_off(store):
        raise ApiError(409, "Finish the timed section first.", code="timed")
    jid = jobs.start(store, "exam-write", lambda job: own.write(store, c, p, n, str(b.get("notes") or "")[:400_000], only, job, pair))
    with store.connect() as con:
        con.execute("INSERT OR IGNORE INTO requests VALUES (?, ?, ?)", (request, json.dumps(jid), jobs.now_iso()))
    return {"job": jid}


@routes.delete("/api/exams/:id")
def drop(req: Request) -> dict[str, Any]:
    store = _mine(req)
    if (store.get_profile() or {}).get("exam_id") == req.params["id"]:
        raise ApiError(409, "This is the test you are studying for now.", "Pick another test first, then remove this one.")
    _plain(lambda: own.remove(store, req.params["id"]))
    return {"ok": True}
