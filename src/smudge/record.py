"""What the student's answers say, for the page, the tutor and the connectors. One light read of the table, one ledger, honest when there is too little."""
from __future__ import annotations

import math
import sqlite3
import statistics
import threading
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import cached_property
from typing import Any
from zoneinfo import ZoneInfo

from smudge.contract import iso_utc
from smudge.deal import REDO_AFTER
from smudge.exams import ExamPack, load_exam
from smudge.mastery import RULE, build_mastery_ledger, wilson

KEEP = 1500                 # judgment: the latest this many answers are read however old they are
RULE_LINE = "A gap closes on new questions, right on 3 different days, at least one on the clock. A redo never closes one."
STATES = {"never": "new", "shaky": "open", "learning": "open", "secure": "secure", "due": "due"}
_kept: dict[tuple, tuple] = {}             # (file, exam, zone) -> (count, last rowid, last id, rows, edits)
_ledgers: dict[tuple, tuple[ExamPack, dict[str, Any]]] = {}
_lock = threading.Lock()
_COLS = ("id", "question_id", "family", "session_id", "answered_at", "correct", "seconds", "clock", "mode", "first_sight", "aided", "confidence",
         "section", "qtype", "subtype", "difficulty", "p_takers", "set_id", "ours", "undated", "clock_miss")


def zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except (KeyError, ValueError, OSError):
        return ZoneInfo("UTC")


class Names:
    """scope -> the words the student reads. None when there is no such topic."""

    def __init__(self, pack: ExamPack):
        self.all: dict[str, str] = {s["id"]: s["short"] for s in pack.sections}
        self.section: dict[str, str] = {s["id"]: s["id"] for s in pack.sections}
        for t in pack.types:
            self.all[t["id"]], self.section[t["id"]] = t["name"], t["section"]
            for u in t.get("subtypes") or []:
                self.all[f"{t['id']}.{u['id']}"], self.section[f"{t['id']}.{u['id']}"] = u["name"], t["section"]

    def __call__(self, scope: str | None) -> str | None:
        return self.all.get(scope or "")


def scope_of(type_: str, subtype: str | None) -> str:
    return f"{type_}.{subtype}" if subtype else type_


def project(cells: list[dict[str, Any]], pack: ExamPack) -> tuple[dict[str, float] | None, int]:
    """(misses on a whole test as {mid, low, high}, answers still needed). Each section counts as the test counts it, however much of it you did.
    An optional section you have not touched is left out."""
    mid = down = up = 0.0
    need = 0
    for s in pack.sections:
        rows = [c for c in cells if c["section"] == s["id"]]
        n, miss = sum(c["first_looks"] for c in rows), sum(c["first_looks"] - c["first_right"] for c in rows)
        if s.get("optional"):
            continue
        need += max(0, RULE["enough"] - n)
        if n < RULE["enough"]:
            continue
        rate = miss / n                                 # a type with few answers leans on the section's rate
        p = sum(c["test_weight"] * (c["first_looks"] - c["first_right"] + 4 * rate) / (c["first_looks"] + 4) for c in rows) / sum(c["test_weight"] for c in rows)
        lo, hi = wilson(p * n, n)
        q = float(s["scored_questions_per_test"])
        mid, down, up = mid + q * p, down + (q * (p - lo)) ** 2, up + (q * (hi - p)) ** 2
    if need:
        return None, need
    return {"mid": round(mid, 1), "low": round(max(0.0, mid - math.sqrt(down)), 1), "high": round(mid + math.sqrt(up), 1)}, 0


@dataclass
class Record:
    con: sqlite3.Connection
    pack: ExamPack
    profile: dict[str, Any]
    now: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def of(cls, store: Any, con: sqlite3.Connection, now: datetime | None = None) -> "Record":
        p = dict(con.execute("SELECT * FROM profile WHERE id = 1").fetchone())
        return cls(con, load_exam(p["exam_id"], store.custom_exams_dir, on=p["test_date"]), p, now or datetime.now(timezone.utc))

    @cached_property
    def tz(self) -> ZoneInfo:
        return zone(self.profile.get("timezone"))

    @cached_property
    def file(self) -> str:
        return self.con.execute("PRAGMA database_list").fetchone()[2]

    @cached_property
    def today(self) -> date:
        return self.now.astimezone(self.tz).date()

    @cached_property
    def names(self) -> Names:
        return Names(self.pack)

    @cached_property
    def days_left(self) -> int | None:
        return (date.fromisoformat(self.profile["test_date"]) - self.today).days if self.profile.get("test_date") else None

    def day(self, iso: str) -> date:
        return datetime.fromisoformat(iso).astimezone(self.tz).date()

    def midnight(self, d: date) -> str:
        return iso_utc(datetime(d.year, d.month, d.day, tzinfo=self.tz))

    @cached_property
    def rows(self) -> list[dict[str, Any]]:
        """Every graded answer, oldest first. Blind review is apart: it is a second look. Kept between requests, so a new answer reads one row, not ten thousand. Any change
        to a row already read moves `edits` (migration 050), and then all are read again. `ours`: a question from here. `undated`: logged without a day of its own, so its day says nothing.
        `clock_miss`: wrong on the clock, right in its blind review. They knew it, so it costs points for time and says nothing against the topic. Treat the rows as read only."""
        key = (self.file, self.pack.id, self.tz.key)
        n, top = self.con.execute("SELECT count(*), COALESCE(max(rowid), 0) FROM answers").fetchone()
        last = lambda r: (self.con.execute("SELECT id FROM answers WHERE rowid = ?", (r,)).fetchone() or [None])[0]  # noqa: E731
        with _lock:
            old = _kept.get(key)
        if old and old[4] != self.edits:
            old = None
        if old and old[:3] == (n, top, last(top)):
            return old[3]
        same = bool(old) and old[2] == last(old[1]) and n - old[0] == self.con.execute("SELECT count(*) FROM answers WHERE rowid > ?", (old[1],)).fetchone()[0]
        got = self.con.execute(
            "SELECT a.id, a.question_id, a.family, a.session_id, a.answered_at, a.correct, a.seconds, a.clock, a.mode, a.first_sight, a.aided, a.confidence,"
            " q.section, q.type, q.subtype, CASE q.difficulty_basis WHEN 'none' THEN NULL ELSE q.difficulty END, q.p_takers, a.set_id, q.playable, CASE WHEN q.origin = 'logged' THEN json_extract(q.source_json, '$.undated') END,"
            " a.correct = 0 AND a.clock = 'section' AND EXISTS (SELECT 1 FROM answers b WHERE b.question_id = a.question_id AND b.set_id = a.set_id AND b.mode = 'blind' AND b.correct = 1 AND b.confidence IS NOT 'guess')"
            " FROM answers a JOIN questions q ON q.id = a.question_id WHERE a.exam_id = ? AND a.mode != 'blind' AND a.correct IS NOT NULL AND a.rowid > ?", (self.pack.id, old[1] if same else 0)).fetchall()
        out = list(old[3]) if same else []
        for r in got:
            d = dict(zip(_COLS, r))
            d["correct"], d["aided"], d["first_sight"] = bool(d["correct"]), bool(d["aided"]), bool(d["first_sight"])
            d["ours"], d["undated"], d["clock_miss"] = bool(d["ours"]), bool(d["undated"]), bool(d["clock_miss"])
            d["dt"] = datetime.fromisoformat(d["answered_at"])
            d["day"] = d["dt"].astimezone(self.tz).date()
            out.append(d)
        out.sort(key=lambda d: (d["answered_at"], d["id"]))
        with _lock:
            if len(_kept) > 8:
                _kept.clear()
            _kept[key] = (n, top, last(top), out, self.edits)
        return out

    @cached_property
    def dated(self) -> list[dict[str, Any]]:
        """The answers whose day is known: the ones that can be today's work, this week's, or the plan's. The rest count towards a topic's rate only."""
        return [r for r in self.rows if not r["undated"]]

    @property
    def edits(self) -> int:
        return self.con.execute("SELECT n FROM edits").fetchone()[0]

    def ledger_at(self, now: datetime, whole_day: bool = False) -> dict[str, Any]:
        """As of `now`. `whole_day`: with everything dated that day, since a result with a date and no time is kept as noon and may have been typed at nine."""
        at = iso_utc(now)
        # Older than twice the window only moves a prior, so the count of old answers never slows a page down.
        old = iso_utc(now - timedelta(days=2 * RULE["window_days"]))
        end = self.midnight(now.astimezone(self.tz).date() + timedelta(days=1)) if whole_day else at
        last = bisect_left(self.rows, end, key=lambda r: r["answered_at"])
        rows = self.rows[min(bisect_left(self.rows, old, key=lambda r: r["answered_at"]), max(0, last - KEEP)):last]          # a history that stopped months ago still counts
        key = (self.file, self.edits, rows[0]["id"] if rows else "", rows[-1]["id"] if rows else "", len(rows), self.pack.id, self.pack.path, self.profile.get("test_date"), at[:13])
        with _lock:
            if key in _ledgers and _ledgers[key][0] is self.pack:           # an outline of your own can change under the same path
                return _ledgers[key][1]
        rows = [r | {"answered_at": at, "dt": now} if r["dt"] > now else r for r in rows]
        out = build_mastery_ledger(rows, self.pack, now=now, tz_name=self.tz.key, causes=False)
        with _lock:
            if len(_ledgers) > 16:
                _ledgers.clear()
            _ledgers[key] = (self.pack, out)
        return out

    @cached_property
    def cells(self) -> dict[str, dict[str, Any]]:
        return {c["type_id"]: c for c in self.ledger_at(self.now + timedelta(seconds=1), whole_day=True)["types"]}

    @cached_property
    def stakes(self) -> dict[str, float]:
        return {t: c["stake"] for t, c in self.cells.items()}

    @cached_property
    def start_at(self) -> dict[str, float]:
        """section -> the level its last twenty first looks point to, once there are three. A starting guess: see placement.py."""
        from smudge.placement import estimate
        by: dict[str, list[tuple[int, bool]]] = defaultdict(list)
        for r in sorted(self.rows, key=lambda r: r["answered_at"]):
            if r["first_sight"] and not r["aided"] and r["difficulty"]:
                by[r["section"]].append((r["difficulty"], r["correct"] or r["clock_miss"]))
        return {s: estimate(v[-20:]) for s, v in by.items() if len(v) >= 3}

    @cached_property
    def level(self) -> dict[str, float]:
        """The difficulty to aim at: harder when most are right. Until a topic has five answers of its own, what the whole section's answers suggest."""
        return {t: self.start_at.get(self.pack.type_by_id[t]["section"], 2.0) if c["first_looks"] < 5 else 1.0 + 3.0 * (c["first_right"] + c["clock_misses"]) / c["first_looks"] for t, c in self.cells.items()}

    @cached_property
    def tally(self) -> dict[str, list[int]]:
        """scope -> [right, answered], first looks without help."""
        out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r in self.rows:
            if r["first_sight"] and not r["aided"]:
                for s in (r["section"], r["qtype"], scope_of(r["qtype"], r["subtype"]) if r["subtype"] else None):
                    if s:
                        out[s][0] += r["correct"]
                        out[s][1] += 1
        return out

    @cached_property
    def months(self) -> dict[str, list[dict[str, Any]]]:
        """topic, or "" for everything -> right and answered by month over the whole record, first looks without help."""
        by: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for r in self.dated:
            if r["first_sight"] and not r["aided"]:
                for t in ("", r["qtype"]):
                    n = by[t][r["day"].isoformat()[:7]]
                    n[0] += r["correct"]
                    n[1] += 1
        return {t: [{"month": m, "right": v[0], "answered": v[1]} for m, v in sorted(ms.items())] for t, ms in by.items()}

    def elsewhere(self, bank: Any, t: dict[str, Any], left: int) -> str:
        """Where more questions on this topic are, once the ones here are nearly gone."""
        timed = bank.count(t["id"], "test") - left
        saved = Counter(q.test for q in bank.questions if q.test and q.type == t["id"] and q.family not in bank.met)
        out = [f"{timed} more come in a timed section." if timed else ""]
        if saved:
            test, n = saved.most_common(1)[0]
            name = self.con.execute("SELECT name FROM tests WHERE id = ?", (test,)).fetchone()
            out.append(f"{name[0] if name else 'A saved test'} has {n}.")
        else:
            out.append(f"{self.pack.official_step} in Sources for more.")
        return " ".join(x for x in out if x)

    def short(self, bank: Any, t: dict[str, Any], c: dict[str, Any], left: int) -> str | None:
        """One line when there are not enough questions left here to say what a topic costs, or to close its gap."""
        if c["need"] > left:
            return f"{left or 'No'} new left here, and it takes {c['need']} to say more. {self.elsewhere(bank, t, left)}"
        if not c["need"] and (c["closes_n"] or 0) > left:
            return f"{f'Only {left}' if left else 'No'} new left here, too few to close it. {self.elsewhere(bank, t, left)}"
        return None

    @cached_property
    def aimed(self) -> dict[str, str]:
        """new family -> the family of the miss it was dealt to prove (study.prove writes it)."""
        return {r[0][6:]: r[1] for r in self.con.execute("SELECT id, result_json FROM requests WHERE id LIKE 'prove:%'")}

    @cached_property
    def misses(self) -> dict[str, dict[str, Any]]:
        """family -> its miss: the latest wrong answer, how often, and where it stands. A right redo is half of it (`prove`): it could be memory.
        It closes when a different question on the same idea, new and without help, is right on a later day. Each such answer closes one miss: the one it was dealt to prove, else the oldest.
        One missed on the clock and right without it (`clock`) has nothing to redo: it closes when a new one of the same topic is right on the clock, on a later day."""
        out: dict[str, dict[str, Any]] = {}
        waiting: dict[str, list[str]] = defaultdict(list)           # idea -> families still open, oldest first
        slow: dict[str, list[str]] = defaultdict(list)              # topic -> the same, for the ones that need the clock. By topic: nobody can ask a timed section for one idea
        for r in self.rows:                                         # oldest first
            f, idea = r["family"], scope_of(r["qtype"], r["subtype"])
            if not r["correct"]:
                old, due = out.get(f), r["dt"] + REDO_AFTER
                for line in (waiting[old["idea"]], slow[old["qtype"]]) if old else ():
                    if f in line:
                        line.remove(f)
                (slow[r["qtype"]] if r["clock_miss"] else waiting[idea]).append(f)
                out[f] = r | {"times": (old["times"] if old else 0) + 1, "state": "clock" if r["clock_miss"] else "due" if due <= self.now else "resting", "due_at": None if r["clock_miss"] else iso_utc(due), "idea": idea, "closed_at": None, "closed_by": None}
                continue
            if f in out and out[f]["state"] not in ("closed", "clock"):
                out[f] |= {"state": "prove", "due_at": None}
            if r["first_sight"] and not r["aided"] and r["confidence"] != "guess" and not r["undated"]:          # one with no day of its own cannot show it was later
                line = [g for g in {*waiting[idea][:2], *waiting[r["qtype"]][:2], *(slow[r["qtype"]][:2] if r["clock"] == "section" else ())} if g != f and out[g]["day"] < r["day"]]      # the front of each line is its oldest
                aim = self.aimed.get(f)                             # dealt to prove this very miss
                if aim in waiting[idea] + waiting[r["qtype"]] and out[aim]["day"] < r["day"]:
                    line = [aim]
                if line:
                    g = min(line, key=lambda g: (out[g]["answered_at"], g))
                    (slow[out[g]["qtype"]] if out[g]["clock_miss"] else waiting[out[g]["idea"]]).remove(g)
                    out[g] |= {"state": "closed", "due_at": None, "closed_at": r["answered_at"], "closed_by": r["id"]}
        return out

    @cached_property
    def open_misses(self) -> dict[str, int]:
        """type -> misses not closed yet."""
        out: dict[str, int] = defaultdict(int)
        for m in self.misses.values():
            out[m["qtype"]] += m["state"] != "closed"
        return out

    @cached_property
    def on_clock(self) -> dict[str, dict[str, Any]]:
        """section -> what its last two timed sections with a blind review showed: how many were missed or left blank on the clock, and how many of those were right without it."""
        out: dict[str, dict[str, Any]] = {}
        since = iso_utc(self.now - timedelta(days=RULE["window_days"]))
        for r in self.con.execute(
                "SELECT x.section, x.started_at, sum(COALESCE(a.correct, 0) = 0) AS missed, sum(COALESCE(a.correct, 0) = 0 AND b.correct = 1 AND b.confidence IS NOT 'guess') AS knew, count(b.id) AS looked"
                " FROM sections x JOIN sets s ON s.id = x.set_id JOIN cards c ON c.set_id = x.set_id LEFT JOIN answers a ON a.id = c.answer_id LEFT JOIN answers b ON b.id = c.blind_answer_id"
                " WHERE s.exam_id = ? AND x.state = 'done' AND x.started_at >= ? GROUP BY x.id ORDER BY x.started_at DESC", (self.pack.id, since)):
            o = out.setdefault(r["section"], {"missed": 0, "knew": 0, "sections": 0, "last": r["started_at"]})
            if r["looked"] and o["sections"] < 2:
                o["missed"], o["knew"], o["sections"] = o["missed"] + r["missed"], o["knew"] + r["knew"], o["sections"] + 1
        return out

    @cached_property
    def short_of_time(self) -> list[str]:
        """Sections where the clock costs more than the questions do, worst first: at least three misses there were right without it, and at least half of all."""
        return sorted((s for s, o in self.on_clock.items() if o["knew"] >= 3 and 2 * o["knew"] >= o["missed"]), key=lambda s: -self.on_clock[s]["knew"])

    def topic(self, t: dict[str, Any], bank: Any) -> dict[str, Any]:
        c = self.cells[t["id"]]
        n, right, enough = c["first_looks"], c["first_right"], c["need"] == 0
        rng = c["misses_per_test_range"]
        w = float(t["test_weight"])
        secs = [r["seconds"] for r in self.rows if r["qtype"] == t["id"] and r["seconds"] and r["first_sight"]][-50:] if enough else []
        r2 = lambda x: round(x, 2)  # noqa: E731
        left, ever = bank.count(t["id"]), self.tally[t["id"]]
        short = self.short(bank, t, c, left)
        return {"left": left, "all": {"right": ever[0], "answered": ever[1]}, "months": self.months.get(t["id"], []), "short": short,
            "scope": t["id"], "name": t["name"], "section": t["section"], "right": right, "answered": n,
            "accuracy": {"mid": r2(right / n), "low": r2(1 - rng[1] / w), "high": r2(min(1, 1 - rng[0] / w))} if enough else None,
            "misses_a_test": {"mid": c["misses_per_test"], "low": rng[0], "high": rng[1]} if enough else None,
            "clock_misses": c["clock_misses"], "need": c["need"], "state": STATES[c["state"]] if c["state"] != "never" or not self.tally[t["id"]][1] else "due" if not n else "open",
            "pace": {"yours": round(statistics.median(secs)), "test": round(self.pack.section_budget_seconds(t["section"]))} if len(secs) >= RULE["enough"] else None,
            "closes": (short or c["closes"]) if enough else None, "open_misses": self.open_misses[t["id"]],
        }

    def weeks(self, n: int = 12) -> list[dict[str, Any]]:
        """Answers by week, Monday first, from the first week with any."""
        start = self.today - timedelta(days=self.today.weekday() + 7 * (n - 1))
        edge, by = self.midnight(start), defaultdict(lambda: [0, 0])
        for r in reversed(self.rows):
            if r["answered_at"] < edge:
                break
            d = self.day(r["answered_at"])
            w = by[d - timedelta(days=d.weekday())]
            w[0] += 1
            w[1] += r["correct"]
        first = min(by, default=self.today - timedelta(days=self.today.weekday()))
        return [{"start": d.isoformat(), "answered": by[d][0], "right": by[d][1]} for k in range(n) if (d := start + timedelta(days=7 * k)) >= first]

    def progress(self) -> dict[str, Any]:
        rng, need = project(list(self.cells.values()), self.pack)
        from smudge.sets import bank_of
        bank = bank_of(self)
        needs = [{"section": s["id"], "name": s["short"], "need": k, "left": bank.count(s["id"])} for s in self.pack.sections if not s.get("optional")
                 and (k := max(0, RULE["enough"] - sum(c["first_looks"] for c in self.cells.values() if c["section"] == s["id"])))]
        topics = sorted((self.topic(t, bank) for t in self.pack.types), key=lambda t: (t["misses_a_test"] is None, -(t["misses_a_test"] or {"mid": 0})["mid"], -t["answered"], t["name"]))
        return {"answered": len(self.rows), "need": need, "needs": needs, "recent": {"days": RULE["window_days"], "answered": sum(c["recent_looks"] for c in self.cells.values()), "older": sum(c["first_looks"] - c["recent_looks"] for c in self.cells.values())}, "misses_a_test": rng, "topics": topics, "weeks": self.weeks(), "scores": scores(self.con, self.pack.id), "rule": RULE_LINE}


def scores(con: sqlite3.Connection, exam: str) -> list[dict[str, Any]]:
    import json
    return [{"id": r["id"], "date": r["date"], "name": r["name"], "total": r["total"], "sections": json.loads(r["sections_json"])}
            for r in con.execute("SELECT * FROM scores WHERE exam_id = ? ORDER BY date, created_at", (exam,))]
