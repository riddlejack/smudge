"""Who is studying what: first run, settings, jobs. Owner: core."""
from __future__ import annotations

import csv
import io
import sqlite3
import tempfile
import threading
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import available_timezones

from smudge import __version__, brand, jobs
from smudge.api.http import App, ApiError, Reply, Request, Routes
from smudge.exams import ExamPackError, load_exam, shown
from smudge.record import zone
from smudge.store import Store, now_utc_iso

routes = Routes()
STAGES = ("starting", "own", "site", "again")
# Settings the page may change, with their defaults. Add a key here and in docs/API.md.
SETTINGS: dict[str, Any] = {"theme": "light", "time_factor": 1.0, "provider": None, "model": None, "effort": None, "chat_open": False, "predict": None}


_swap = threading.Lock()


def own(app: App) -> Store:
    """The person's own records, whoever is showing."""
    return app.extra.get("own") or app.store


def show_sample(app: App, on: bool, exam: str | None = None) -> None:
    from smudge.demo import sample_store
    with _swap:
        mine = own(app)
        if not on:
            app.store, app.sample = mine, False
            app.extra.pop("own", None)
            return
        exam = exam or (mine.get_profile() or {}).get("exam_id") or "lsat"
        app.store, app.extra["own"], app.sample = sample_store(mine, exam), mine, True
        app.extra["sample"] = app.store                     # another tab may still be showing it after this one goes back


def today_for(profile: dict[str, Any] | None) -> date:
    return datetime.now(zone((profile or {}).get("timezone"))).date()


def profile_out(p: dict[str, Any] | None) -> dict[str, Any] | None:
    if not p or not p.get("onboarded_at") and not p.get("is_sample"):
        return None
    return {"exam": p["exam_id"], "test_date": p["test_date"], "stage": p["stage"] or "own", "site": p["site"], "goal": p["target_score"],
            "hours": p["hours_per_week"], "timezone": p["timezone"]}


def state(req: Request) -> dict[str, Any]:
    p = req.store.get_profile()
    out = profile_out(p)
    from smudge.api.exams import rows            # here, because it uses the modules this package is still loading
    exam = None
    if out:
        with req.store.connect() as con:
            cards = con.execute("SELECT count(*) FROM words WHERE exam_id = ? AND hidden_at IS NULL", (out["exam"],)).fetchone()[0]
        exam = load_exam(out["exam"], req.store.custom_exams_dir, on=p["test_date"]).to_public_dict() | {"cards": cards}
    today = today_for(p)
    return {
        "version": __version__, "name": brand.NAME, "profile": out, "today": today.isoformat(),
        "days_left": (date.fromisoformat(p["test_date"]) - today).days if out and p["test_date"] else None,
        "exam": exam, "exams": rows(req.store),
        "sample": req.whose == "sample", "start": brand.SLUG, "settings": settings(req),
    }


def settings(req: Request) -> dict[str, Any]:
    mine = own(req.app)
    return {k: mine.get_setting(k, d) for k, d in SETTINGS.items()} | {"data_dir": str(mine.data_dir)}


def save_profile(req: Request, b: dict[str, Any]) -> None:
    """Write the profile fields present in b. Everything is checked before anything is written."""
    cols: dict[str, Any] = {}
    if "exam" in b:
        try:
            cols["exam_id"] = load_exam(b["exam"], req.store.custom_exams_dir).id
        except ExamPackError:
            raise ApiError(400, "That test is not one we know.", "Pick one from the list.") from None
    if "test_date" in b:
        try:
            cols["test_date"] = date.fromisoformat(b["test_date"]).isoformat() if b["test_date"] else None
        except (TypeError, ValueError):
            raise ApiError(400, "That date is not readable.", "Pick a day, or choose Not sure.") from None
    if "stage" in b:
        if b["stage"] not in STAGES:
            raise ApiError(400, "Pick where you are.")
        cols["stage"] = b["stage"]
    if b.get("timezone"):
        if b["timezone"] not in available_timezones():
            raise ApiError(400, "That time zone is not one we know.")
        cols["timezone"] = b["timezone"]
    if "hours" in b:
        try:
            cols["hours_per_week"] = min(80.0, max(1.0, float(b["hours"])))
        except (TypeError, ValueError):
            raise ApiError(400, "Hours a week must be a number.") from None
    for k, col in (("site", "site"), ("goal", "target_score")):
        if k in b:
            cols[col] = str(b[k]).strip()[:80] or None if b[k] is not None else None
    if not cols:
        return
    now = req.store.get_profile() or {}
    if now.get("onboarded_at") and cols.get("exam_id") not in (None, now["exam_id"]):       # each exam has its own day and target: put this one's away, bring the other's back
        kept = req.store.get_setting("exam_dates", {})
        kept[now["exam_id"]] = {"test_date": now["test_date"], "target_score": now["target_score"]}
        cols = (kept.get(cols["exam_id"]) or {"test_date": None, "target_score": None}) | cols
        req.store.set_setting("exam_dates", kept)
    with req.store.transaction() as con:
        if not con.execute("SELECT 1 FROM profile").fetchone():
            con.execute("INSERT INTO profile(id, exam_id, created_at) VALUES (1, ?, ?)", (cols.get("exam_id", "gre"), now_utc_iso()))
        con.execute(f"UPDATE profile SET {', '.join(f'{k} = ?' for k in cols)}", tuple(cols.values()))


@routes.get("/api/health")
def health(req: Request) -> dict[str, Any]:
    return {"ok": True, "version": __version__}


@routes.get("/api/state")
def get_state(req: Request) -> dict[str, Any]:
    return state(req)


@routes.post("/api/onboarding")
def onboard(req: Request) -> dict[str, Any]:
    req.need("exam", "stage")
    show_sample(req.app, False)                         # starting their own ends the sample
    req.record = "own"
    save_profile(req, req.json())
    with req.store.connect() as con:
        con.execute("UPDATE profile SET onboarded_at = COALESCE(onboarded_at, ?)", (now_utc_iso(),))
    return state(req)


@routes.patch("/api/settings")
def patch_settings(req: Request) -> dict[str, Any]:
    b = req.json()
    if "theme" in b and b["theme"] not in ("system", "light", "dark"):
        raise ApiError(400, "Theme is system, light or dark.")
    if "time_factor" in b and b["time_factor"] not in (1, 1.25, 1.5, 2):
        raise ApiError(400, "Extra time is 1, 1.25, 1.5 or 2.")
    if b.get("predict") not in (None, "on", "off"):
        raise ApiError(400, "Your answer before the choices is on, off or not asked yet.")
    if req.whose == "sample" and b.get("exam"):
        show_sample(req.app, True, load_exam(b["exam"]).id)
    save_profile(req, b)
    for k in SETTINGS.keys() & b.keys():
        own(req.app).set_setting(k, b[k])
    return state(req)


@routes.get("/api/jobs/:id")
def job(req: Request) -> dict[str, Any]:
    j = jobs.get(req.store, req.params["id"])
    if not j:
        raise ApiError(404, "That job is not here any more.")
    return j


@routes.post("/api/sample")
def sample(req: Request) -> dict[str, Any]:
    b = req.json()
    on, exam = bool(b.get("on")), b.get("exam")
    if exam is not None and exam not in shown():
        raise ApiError(404, "There is no made-up student for that test.")
    show_sample(req.app, on, exam)
    req.record = "sample" if on else "own"
    return state(req)


@routes.get("/api/export")
def export(req: Request) -> Reply:
    """Their records as files other programs read, and the database itself. Keys and passwords are not in it."""
    store, buf = own(req.app), io.BytesIO()
    tables = {
        "answers.csv": "SELECT a.answered_at AS date, a.exam_id AS exam, q.section, q.type, q.subtype, a.question_id, CASE a.correct WHEN 1 THEN 'right' WHEN 0 THEN 'wrong' END AS result, a.given_json AS given,"
                       " a.seconds, q.difficulty, a.clock, a.mode, a.source, r.cause, r.note FROM answers a JOIN questions q ON q.id = a.question_id LEFT JOIN reviews r ON r.answer_id = a.id ORDER BY a.answered_at",
        "words.csv": "SELECT word, meaning, list, CASE stage WHEN 0 THEN 'new' WHEN 1 THEN 'learning' ELSE 'known' END AS state, due_at FROM words WHERE hidden_at IS NULL AND (origin != 'pack' OR stage > 0) ORDER BY word",
        "notes.csv": "SELECT created_at, kind, by, text, question_id, topic FROM notes WHERE deleted_at IS NULL ORDER BY created_at",
        "scores.csv": "SELECT date, exam_id AS exam, name, total, sections_json AS sections FROM scores ORDER BY date",
    }
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z, store.connect() as con, tempfile.TemporaryDirectory() as tmp:
        for name, sql in tables.items():
            cur, out = con.execute(sql), io.StringIO()
            w = csv.writer(out)
            w.writerow([c[0] for c in cur.description])
            w.writerows(cur)
            z.writestr(name, "\ufeff" + out.getvalue())
        copy = sqlite3.connect(Path(tmp) / "copy.db")
        con.backup(copy)
        copy.close()
        z.write(Path(tmp) / "copy.db", f"{brand.SLUG}.db")
    day = datetime.now().date().isoformat()
    return Reply(buf.getvalue(), type="application/zip", headers={"Content-Disposition": f'attachment; filename="{brand.SLUG}-{day}.zip"'})
