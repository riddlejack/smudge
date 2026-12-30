"""The student's records. Kept outside the repo, so no commit can include them. The tables are in migrations/.

The Row methods (upsert_question, insert_attempt, fetch_attempts) are the 0.1 interface that analytics, mastery and import use.
New code reads and writes the tables through connect() and items.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets as pysecrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from zoneinfo import available_timezones

from smudge import brand, db, items
from smudge.contract import (
    AttemptRow,
    ContractError,
    DiagnosisRow,
    QuestionRow,
    iso_utc,
    validate_attempt,
    validate_diagnosis,
    validate_question,
)
from smudge.exams import ExamPack, load_exam

def default_data_dir() -> Path:
    env = next((v for n in (brand.HOME_ENV, *(f"{w.upper()}_HOME" for w in brand.WAS)) if (v := os.environ.get(n))), None)
    if env:
        return Path(env).expanduser().resolve()
    new = Path.home() / brand.HOME_DIR
    return (new if new.exists() else next((p for w in brand.WAS if (p := Path.home() / f".{w}").is_dir()), new)).resolve()


def now_utc_iso() -> str:
    return iso_utc(datetime.now(timezone.utc))


def load_or_create_secrets(data_dir: Path) -> dict[str, str]:
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = data_dir / "secrets.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    secrets = {
        "api_token": pysecrets.token_urlsafe(24),
        "mcp_token": pysecrets.token_urlsafe(24),
    }
    path.write_text(json.dumps(secrets, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return secrets


def answer_text(v: Any) -> str | None:
    """An answer or key as words: 'B', 'A, C', '3/4', 'i A, ii D'."""
    if v is None:
        return None
    if isinstance(v, dict):
        return str(v["value"]) if "value" in v else ", ".join(f"{k} {x}" for k, x in v.items())
    return ", ".join(map(str, v)) if isinstance(v, list) else str(v)


class Store:
    """Thin, explicit SQLite store with schema versioning."""

    def __init__(self, data_dir: Path | None = None, db_name: str | None = None):
        self.data_dir = (data_dir or default_data_dir()).resolve()
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db_path = self.data_dir / db_name if db_name else brand.records(self.data_dir)
        self.custom_exams_dir = self.data_dir / "exams"
        db.migrate(self.db_path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        con = db.open_db(self.db_path)
        try:
            with con:
                yield con
        finally:
            con.close()

    def transaction(self):
        """BEGIN IMMEDIATE. For every read-then-write."""
        return db.transaction(self.db_path)

    # ---- settings ----
    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.connect() as con:
            r = con.execute("SELECT value_json FROM settings WHERE key = ?", (key,)).fetchone()
        return json.loads(r[0]) if r else default

    def set_setting(self, key: str, value: Any) -> None:
        with self.connect() as con:
            con.execute("INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json", (key, json.dumps(value)))

    # ---- the bank ----
    def put_passage(self, con: sqlite3.Connection, p: dict[str, Any]) -> None:
        con.execute(
            "INSERT INTO passages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET kind = excluded.kind, title = excluded.title, body = excluded.body,"
            " parts_json = excluded.parts_json, figure_json = excluded.figure_json, source_json = excluded.source_json, hash = excluded.hash",
            (p["id"], p["exam"], p.get("kind", "prose"), p.get("title"), p.get("body") or "", json.dumps(p.get("parts") or []),
             json.dumps(p["figure"]) if p.get("figure") else None, json.dumps(p.get("source") or {}),
             hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()[:16]),
        )

    def put_item(self, con: sqlite3.Connection, it: dict[str, Any], passage_body: str = "", pack: str | None = None, test_id: str | None = None) -> str:
        """Add or update one checked item (docs/ITEMS.md). Returns its family. Pass passages first."""
        fam = items.family_of(it, passage_body)
        kind = {"t": "template", "h": "content", "i": "item"}[fam[0]]
        con.execute("INSERT OR IGNORE INTO families(id, exam_id, kind) VALUES (?, ?, ?)", (fam, it["exam"], kind))
        row = {
            "id": it["id"], "exam_id": it["exam"], "section": it["section"], "type": it["type"], "subtype": it.get("subtype"),
            "skills_json": json.dumps(it.get("skills") or []), "difficulty": it["difficulty"], "difficulty_basis": it.get("difficulty_basis", "guess"),
            "response_json": json.dumps(it["response"]), "directions": it.get("directions"), "stem": it["stem"], "passage_id": it.get("passage"),
            "focus": it.get("focus"), "figure_json": json.dumps(it["figure"]) if it.get("figure") else None, "choices_json": json.dumps(it.get("choices") or []),
            "key_json": json.dumps(it["key"]) if it.get("key") is not None else None, "explanation_json": json.dumps(it.get("explanation") or {}),
            "origin": it["source"]["origin"], "source_json": json.dumps(it["source"]), "key_origin_json": json.dumps(it.get("key_origin") or {}),
            "family": fam, "variant": it.get("variant"), "hash": items.content_hash(it, passage_body), "pack": pack, "test_id": test_id,
            "multi_part": int(it["response"]["kind"] in ("blanks", "grid")), "playable": int(it.get("key") is not None), "created_at": now_utc_iso(),
        }
        keep = ("id", "created_at", "test_id")
        con.execute(
            f"INSERT INTO questions({', '.join(row)}) VALUES ({', '.join('?' * len(row))}) ON CONFLICT(id) DO UPDATE SET "
            + ", ".join(f"{k} = excluded.{k}" for k in row if k not in keep), tuple(row.values()),
        )
        return fam

    def get_item(self, qid: str) -> dict[str, Any] | None:
        """The whole item, key included. Send items.public(item) to the page or a model until an answer is in."""
        with self.connect() as con:
            r = con.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        return self.row_item(r) if r else None

    @staticmethod
    def row_item(r: sqlite3.Row) -> dict[str, Any]:
        load = lambda k, d: json.loads(r[k]) if r[k] else d  # noqa: E731
        return {
            "id": r["id"], "exam": r["exam_id"], "section": r["section"], "type": r["type"], "subtype": r["subtype"], "skills": load("skills_json", []),
            "difficulty": r["difficulty"], "difficulty_basis": r["difficulty_basis"], "response": load("response_json", {"kind": "one"}), "directions": r["directions"],
            "stem": r["stem"], "passage": r["passage_id"], "focus": r["focus"], "figure": load("figure_json", None), "choices": load("choices_json", []),
            "key": load("key_json", None), "explanation": load("explanation_json", {}), "source": load("source_json", {}) | {"origin": r["origin"]},
            "key_origin": load("key_origin_json", {}), "family": r["family"], "variant": r["variant"],
        }

    def get_passage(self, pid: str) -> dict[str, Any] | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM passages WHERE id = ?", (pid,)).fetchone()
        return r and {"id": r["id"], "exam": r["exam_id"], "kind": r["kind"], "title": r["title"], "body": r["body"], "parts": json.loads(r["parts_json"]),
                      "figure": json.loads(r["figure_json"] or "null"), "source": json.loads(r["source_json"])}

    def load_packs(self) -> int:
        """Put the packaged questions and words in the database. Only packs whose file changed are read in. Answers are never touched."""
        from smudge import bank, moved

        loaded = 0
        with self.transaction() as con:                 # one for all: on Windows each one costs a new student a tenth of a second
            for f in bank.pack_files():
                raw = f.read_bytes()
                digest = hashlib.sha256(raw).hexdigest()[:16]
                data = json.loads(raw)
                have = con.execute("SELECT hash FROM packs WHERE id = ?", (data["pack"],)).fetchone()
                if have and have[0] == digest:
                    continue
                bodies = {}
                for p in data.get("passages") or []:
                    self.put_passage(con, p)
                    bodies[p["id"]] = p.get("body") or ""
                ids = []
                for it in data.get("items") or []:
                    self.put_item(con, it, bodies.get(it.get("passage") or "", ""), pack=data["pack"])
                    ids.append(it["id"])
                if "items" in data:                     # gone from the pack: keep the row for its answers, stop dealing it
                    con.execute("UPDATE questions SET retired_at = CASE WHEN id IN (SELECT value FROM json_each(?)) THEN NULL ELSE ? END WHERE pack = ?",
                                (json.dumps(ids), now_utc_iso(), data["pack"]))
                for w in data.get("words") or []:
                    con.execute(
                        "INSERT INTO words(id, exam_id, word, pos, meaning, examples_json, near_json, list, rank, origin, added_at) VALUES (?,?,?,?,?,?,?,?,?,'pack',?)"
                        " ON CONFLICT(exam_id, word) DO UPDATE SET pos = excluded.pos, meaning = excluded.meaning, examples_json = excluded.examples_json,"
                        " near_json = excluded.near_json, list = excluded.list, rank = excluded.rank WHERE words.origin = 'pack'",
                        (f"{data['exam']}:{w['word'].lower()}", data["exam"], w["word"], w.get("pos"), w["meaning"], json.dumps(w["examples"]),
                         json.dumps(w.get("near") or []), w.get("list") or data["title"], w.get("rank"), now_utc_iso()),
                    )
                con.execute("INSERT OR REPLACE INTO packs VALUES (?, ?, ?, ?, ?)",
                            (data["pack"], data["exam"], digest, len(ids) or len(data.get("words") or []), now_utc_iso()))
                loaded += 1
            moved.apply_all(con)                        # answers to a topic since renamed or split go with it
        return loaded

    def get_profile(self) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM profile WHERE id = 1").fetchone()
            return dict(row) if row else None

    def set_profile(
        self,
        exam_id: str,
        display_name: str = "Student",
        target_score: str | None = None,
        test_date: str | None = None,
        hours_per_week: float = 10.0,
        tz_name: str = "UTC",
        is_sample: bool = False,
    ) -> dict[str, Any]:
        pack = load_exam(exam_id, self.custom_exams_dir)
        if tz_name not in available_timezones():
            raise ContractError(f"Time zone {tz_name!r} is not one we know. Use a name like America/Chicago.")
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO profile(id, exam_id, display_name, target_score, test_date, hours_per_week, timezone, is_sample, created_at)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    exam_id = excluded.exam_id,
                    display_name = excluded.display_name,
                    target_score = excluded.target_score,
                    test_date = excluded.test_date,
                    hours_per_week = excluded.hours_per_week,
                    timezone = excluded.timezone,
                    is_sample = excluded.is_sample
                """,
                (
                    pack.id,
                    display_name,
                    target_score,
                    test_date,
                    float(hours_per_week),
                    tz_name,
                    1 if is_sample else 0,
                    now_utc_iso(),
                ),
            )
        return self.get_profile() or {}

    def active_exam(self) -> ExamPack:
        prof = self.get_profile()
        if not prof:
            raise ContractError("No student profile configured. Run `smudge init --exam <id>` or `smudge demo`.")
        return load_exam(prof["exam_id"], self.custom_exams_dir, on=prof["test_date"])

    def upsert_question(self, q: QuestionRow) -> None:
        """A question we know from a record, often without its text. Never overwrites a banked one."""
        choices = []
        for k, c in enumerate(q.choices):
            m = re.match(r"\s*\(?([A-Za-z])[).:]\s*(.*)", c, re.S)
            choices.append({"id": m[1].upper(), "text": m[2]} if m else {"id": chr(65 + k), "text": c})
        fam = f"i:{q.id}"
        with self.connect() as con:
            con.execute("INSERT OR IGNORE INTO families(id, exam_id, kind) VALUES (?, ?, 'item')", (fam, q.exam_id))
            con.execute(
                """
                INSERT INTO questions(id, exam_id, section, type, difficulty, stem, choices_json, key_json, explanation_json, origin, source_json,
                    family, hash, p_takers, multi_part, playable, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'logged', ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    section = excluded.section, type = excluded.type, difficulty = excluded.difficulty, source_json = excluded.source_json,
                    stem = COALESCE(excluded.stem, stem),
                    choices_json = CASE WHEN excluded.choices_json != '[]' THEN excluded.choices_json ELSE choices_json END,
                    key_json = COALESCE(excluded.key_json, key_json),
                    explanation_json = CASE WHEN excluded.explanation_json != '{}' THEN excluded.explanation_json ELSE explanation_json END,
                    p_takers = COALESCE(excluded.p_takers, p_takers), multi_part = excluded.multi_part, playable = MAX(playable, excluded.playable)
                WHERE origin = 'logged'
                """,
                (q.id, q.exam_id, q.section, q.qtype, q.difficulty, q.prompt, json.dumps(choices), None if q.answer_key is None else json.dumps(q.answer_key),
                 json.dumps({"full": q.explanation} if q.explanation else {}), json.dumps({"name": q.source, "url": q.source_url}), fam, fam, q.p_takers,
                 int(q.multi_part), int(bool(q.prompt and choices and q.answer_key)), now_utc_iso()),
            )

    def insert_attempt(self, a: AttemptRow, import_id: str | None = None) -> bool:
        """Add an answer once. True if it was new. Also marks the question as met, so it is never dealt as new."""
        with self.transaction() as con:
            fam = con.execute("SELECT family FROM questions WHERE id = ?", (a.question_id,)).fetchone()
            if not fam:
                raise ContractError(f"Unknown question {a.question_id!r}")
            fam = fam[0]
            seen = con.execute("SELECT 1 FROM exposures WHERE family = ? AND at < ? LIMIT 1", (fam, a.answered_at)).fetchone()
            cur = con.execute(
                """
                INSERT OR IGNORE INTO answers(id, question_id, family, exam_id, session_id, answered_at, given_json, correct, seconds, clock, mode, first_sight,
                    source, confidence, aided, struck_json, parts_json, section_position, platform_test_id, session_started_at, session_ended_at, import_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (a.id, a.question_id, fam, a.exam_id, a.session_id, a.answered_at, None if a.given is None else json.dumps(a.given),
                 None if a.correct is None else int(a.correct), a.seconds, a.clock, a.mode, int(not seen), a.source, a.confidence, int(a.aided),
                 json.dumps(a.eliminated), json.dumps(a.parts), a.section_position, a.platform_test_id, a.session_started_at, a.session_ended_at, import_id),
            )
            if cur.rowcount:
                con.execute("INSERT INTO exposures(family, question_id, at, kind, correct) VALUES (?, ?, ?, 'external', ?)",
                            (fam, a.question_id, a.answered_at, None if a.correct is None else int(a.correct)))
            return cur.rowcount > 0

    def upsert_diagnosis(self, d: DiagnosisRow) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO reviews(
                    answer_id, cause, secondary_cause, stage, severity, evidence,
                    fix, why_correct, why_given_wrong, by, student_override, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(answer_id) DO UPDATE SET
                    cause = excluded.cause,
                    secondary_cause = excluded.secondary_cause,
                    stage = excluded.stage,
                    severity = excluded.severity,
                    evidence = excluded.evidence,
                    fix = excluded.fix,
                    why_correct = COALESCE(excluded.why_correct, reviews.why_correct),
                    why_given_wrong = COALESCE(excluded.why_given_wrong, reviews.why_given_wrong),
                    by = excluded.by,
                    student_override = excluded.student_override,
                    created_at = excluded.created_at
                """,
                (
                    d.attempt_id,
                    d.cause,
                    d.secondary_cause,
                    d.stage,
                    d.severity,
                    d.evidence,
                    d.fix,
                    d.why_correct,
                    d.why_given_wrong,
                    d.by,
                    1 if d.student_override else 0,
                    d.created_at or now_utc_iso(),
                ),
            )

    def add_note(self, text: str, question_id: str | None = None, attempt_id: str | None = None, author: str = "you", kind: str = "note",
                 topic: str | None = None, thread_id: str | None = None) -> str:
        nid = "n" + pysecrets.token_hex(6)
        with self.connect() as con:
            con.execute("INSERT INTO notes(id, kind, text, by, question_id, answer_id, topic, thread_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (nid, kind, text.strip(), author, question_id, attempt_id, topic, thread_id, now_utc_iso()))
        return nid

    def import_records(
        self,
        records: list[dict[str, Any]],
        pack: ExamPack,
        source: str = "csv",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Validate all rows against the exam pack before writing anything.

        Returns counts of valid questions, misses, added/skipped attempts, and
        any row-level validation errors. Nothing is committed if any row fails.
        """
        validated: list[tuple[QuestionRow, AttemptRow, DiagnosisRow | None]] = []
        errors: list[dict[str, Any]] = []

        for idx, rec in enumerate(records, start=1):
            try:
                q_in = {
                    "id": rec.get("question_id") or rec.get("id"),
                    "exam_id": rec.get("exam_id") or pack.id,
                    "section": rec.get("section"),
                    "qtype": rec.get("qtype"),
                    "difficulty": rec.get("difficulty", 2),
                    "source": rec.get("source") or source,
                    "source_url": rec.get("source_url"),
                    "prompt": rec.get("prompt"),
                    "choices": rec.get("choices") or [],
                    "answer_key": rec.get("answer_key"),
                    "explanation": rec.get("explanation"),
                    "p_takers": rec.get("p_takers"),
                }
                q_row = validate_question(q_in, pack)

                # Deterministic fallback attempt id so re-importing the same CSV adds nothing.
                aid = str(rec.get("attempt_id") or "").strip()
                if not aid:
                    sig = f"{q_row.id}|{rec.get('session_id')}|{rec.get('answered_at')}|{rec.get('given') or ''}"
                    aid = "att_" + hashlib.sha256(sig.encode("utf-8")).hexdigest()[:16]

                a_in = {
                    "id": aid,
                    "question_id": q_row.id,
                    "exam_id": pack.id,
                    "session_id": rec.get("session_id") or f"sess_{str(rec.get('answered_at') or '')[:10]}",
                    "answered_at": rec.get("answered_at"),
                    "given": rec.get("given"),
                    "correct": rec.get("correct"),
                    "seconds": rec.get("seconds"),
                    "clock": rec.get("clock") or "untimed",
                    "mode": rec.get("mode") or ("section" if str(rec.get("clock") or "").lower() == "section" else "drill"),
                    "source": rec.get("source") or source,
                    "confidence": rec.get("confidence"),
                    "aided": rec.get("aided", False),
                    "eliminated": rec.get("eliminated") or [],
                    "parts": rec.get("parts") or {},
                    "section_position": rec.get("section_position"),
                    "platform_test_id": rec.get("platform_test_id"),
                    "session_started_at": rec.get("session_started_at"),
                    "session_ended_at": rec.get("session_ended_at"),
                }
                a_row = validate_attempt(a_in, pack)

                d_row = None
                if rec.get("cause"):
                    d_row = validate_diagnosis(
                        {
                            "attempt_id": a_row.id,
                            "cause": rec["cause"],
                            "secondary_cause": rec.get("secondary_cause"),
                            "stage": rec.get("stage"),
                            "severity": rec.get("severity") or "skill_gap",
                            "evidence": rec.get("evidence") or "Imported with session log.",
                            "fix": rec.get("fix") or "Review cause habit before next timed set.",
                            "by": rec.get("diagnosis_by") or "import",
                        },
                        pack,
                        section_id=q_row.section,
                    )
                validated.append((q_row, a_row, d_row))
            except ContractError as exc:
                errors.append({"row": idx, "error": str(exc)})

        missed_count = sum(1 for _, a, _ in validated if a.correct is False)
        result: dict[str, Any] = {
            "total": len(records),
            "valid": len(validated),
            "missed": missed_count,
            "unclear": len(errors),
            "errors": errors,
            "added": 0,
            "skipped": 0,
            "dry_run": dry_run,
        }
        if errors or dry_run:
            return result

        added = 0
        skipped = 0
        import_id = "i" + pysecrets.token_hex(6)
        for q_row, a_row, d_row in validated:
            self.upsert_question(q_row)
            if self.insert_attempt(a_row, import_id=import_id):
                added += 1
            else:
                skipped += 1
            if d_row:
                self.upsert_diagnosis(d_row)

        payload_hash = hashlib.sha256(
            json.dumps([a.id for _, a, _ in validated]).encode("utf-8")
        ).hexdigest()[:16]
        with self.connect() as con:
            con.execute(
                "INSERT INTO imports(id, state, source, file_hash, rows_added, rows_skipped, created_at) VALUES (?, 'saved', ?, ?, ?, ?, ?)",
                (import_id, source, payload_hash, added, skipped, now_utc_iso()),
            )
        result["added"] = added
        result["skipped"] = skipped
        return result
