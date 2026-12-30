"""Exam pack loader and strict validator.

An exam pack is pure data (no code):
  - exam.json    sections, counts, minutes, breaks, scale, hard threshold. `blocks` are a section's timed parts on the real test.
                 `formats` holds a changed test: the last one whose `from` is on or before the test date replaces the fields it names
  - types.json   question types with section binding and per-test weights
  - subtypes.<section>.json   optional, {type id: [{id, name}]}; each type gains a `subtypes` list
  - causes.json  structured miss cause codes by stage and section
  - sources.md   official test-maker references behind every figure

Unknown exams, sections, types, or causes raise ExamPackError; nothing ever
defaults silently.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

BUILTIN_EXAMS_DIR = Path(__file__).resolve().parent / "data" / "exams"


class ExamPackError(ValueError):
    """Raised when an exam pack is missing, malformed, or referenced with an unknown id."""


@dataclass(frozen=True)
class ExamPack:
    id: str
    name: str
    full_name: str
    scale: dict[str, Any]
    sections: tuple[dict[str, Any], ...]
    types: tuple[dict[str, Any], ...]
    causes: tuple[dict[str, Any], ...]
    stages: tuple[str, ...]
    test_day_timer: tuple[dict[str, Any], ...]
    difficulty_levels: tuple[int, ...]
    hard_level_min: int
    sources_md: str
    path: Path
    essay: dict[str, Any] | None = None         # a part of the test we do not teach, and the publisher's page for it
    full_test: dict[str, Any] | None = None     # the sections of one whole test, in order, with the breaks
    about: dict[str, Any] | None = None         # who runs it, which year, how it is asked, where to look it up: ABOUT, docs/EXAMS.md

    @property
    def section_by_id(self) -> dict[str, dict[str, Any]]:
        return {s["id"]: s for s in self.sections}

    @property
    def type_by_id(self) -> dict[str, dict[str, Any]]:
        return {t["id"]: t for t in self.types}

    @property
    def cause_by_id(self) -> dict[str, dict[str, Any]]:
        return {c["id"]: c for c in self.causes}

    def section_budget_seconds(self, section_id: str) -> float:
        sec = self.section_by_id.get(section_id)
        if not sec:
            raise ExamPackError(f"Unknown section {section_id!r} for exam {self.id!r}")
        return float(sec["seconds_per_question"])

    def require_section(self, section_id: str) -> dict[str, Any]:
        sec = self.section_by_id.get(section_id)
        if not sec:
            valid = ", ".join(sorted(self.section_by_id))
            raise ExamPackError(
                f"Unknown section {section_id!r} for exam {self.id!r} (valid: {valid})"
            )
        return sec

    def require_type(self, type_id: str, section_id: str | None = None) -> dict[str, Any]:
        qt = self.type_by_id.get(type_id)
        if not qt:
            valid = ", ".join(sorted(self.type_by_id))
            raise ExamPackError(
                f"Unknown question type {type_id!r} for exam {self.id!r} (valid: {valid})"
            )
        if section_id is not None and qt["section"] != section_id:
            raise ExamPackError(
                f"Question type {type_id!r} belongs to section {qt['section']!r}, not {section_id!r}"
            )
        return qt

    def require_cause(self, cause_id: str, section_id: str | None = None) -> dict[str, Any]:
        if cause_id.startswith("OTHER:"):
            label = cause_id.split(":", 1)[1].strip()
            if not label:
                raise ExamPackError("OTHER: cause requires a short label")
            return {"id": cause_id, "label": label, "stage": "evaluating_choices", "sections": list(self.section_by_id)}
        c = self.cause_by_id.get(cause_id)
        if not c:
            valid = ", ".join(sorted(self.cause_by_id))
            raise ExamPackError(
                f"Unknown cause {cause_id!r} for exam {self.id!r} (valid: {valid})"
            )
        if section_id is not None and section_id not in c["sections"]:
            raise ExamPackError(
                f"Cause {cause_id!r} does not apply to section {section_id!r} in exam {self.id!r}"
            )
        return c

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "full_name": self.full_name,
            "scale": self.scale,
            "sections": list(self.sections),
            "types": list(self.types),
            "causes": list(self.causes),
            "stages": list(self.stages),
            "test_day_timer": list(self.test_day_timer),
            "difficulty_levels": list(self.difficulty_levels),
            "hard_level_min": self.hard_level_min,
            "essay": self.essay,
            **self.card(),
        }

    @property
    def start(self) -> list[str]:
        """Topics a beginner should meet first, best first. Empty: nobody has said."""
        return list((self.about or {}).get("start", []))

    @property
    def official_step(self) -> str:
        """Where to send a student when ours run out. Only the exams we know by heart are sure to have whole official tests for free."""
        card = self.card()
        return "Get a free official test" if card["status"] == "ready" and not card["own"] else "See official practice"

    def card(self) -> dict[str, Any]:
        """What the picker and the pages need to say about an exam. Every key is always there."""
        a = self.about or {}
        return {"group": a.get("group", "Other"), "family": a.get("family"), "aliases": a.get("aliases", []), "status": a.get("status", "ready"), "edition": a.get("edition"),
                "body": a.get("body"), "links": a.get("links", []), "question_formats": a.get("question_formats", []), "missing": a.get("missing", []), "know": a.get("know", []), "knowledge": bool(a.get("knowledge")), "own": a.get("own")}


GROUPS = ("Graduate school", "College", "Law", "Medicine and health", "Finance", "Accounting and tax", "Technology", "Projects and people", "Actuarial and risk", "Added by you", "Other")
STATUSES = ("ready", "starter", "outline")      # full bank, a starting set, or no questions of ours
SCALES = ("points", "pass_fail", "none")         # none: the body reports nothing a student could log as a number
ABOUT = ("group", "family", "aliases", "status", "edition", "body", "links", "question_formats", "missing", "own", "knowledge", "start", "know", "last_week")


def _about(exam: dict[str, Any], where: str) -> dict[str, Any]:
    """The parts of exam.json that describe the exam to a person. Optional on the first five packs, checked when present."""
    a = {k: exam[k] for k in ABOUT if exam.get(k) is not None}
    bad: list[str] = []
    if a.get("group", "Other") not in GROUPS:
        bad.append(f"group must be one of {', '.join(GROUPS)}")
    if a.get("status", "ready") not in STATUSES:
        bad.append(f"status must be one of {', '.join(STATUSES)}")
    fam = a.get("family")
    if fam is not None and (not isinstance(fam, dict) or not fam.get("id") or not fam.get("name")):
        bad.append("family is {id, name, order?}")
    ed = a.get("edition")
    if ed is not None:
        if not isinstance(ed, dict) or not ed.get("year") or not ed.get("checked"):
            bad.append("edition is {year, checked, from?, until?, next?}")
        else:
            for k in ("checked", "from", "until"):
                try:
                    ed.get(k) is None or date.fromisoformat(ed[k])
                except (TypeError, ValueError):
                    bad.append(f"edition.{k} must be YYYY-MM-DD")
    body = a.get("body")
    if body is not None and (not isinstance(body, dict) or not body.get("name") or not re.match(r"https?://", str(body.get("url")))):
        bad.append("body is {name, url}")
    for x in a.get("links", []):
        if not isinstance(x, dict) or not x.get("name") or not x.get("what") or not re.match(r"https?://", str(x.get("url"))):
            bad.append(f"links: each is {{name, what, url, free?, account?, sections?}}, got {str(x)[:80]}")
        elif type(x.get("sections", 0)) is not int or x.get("sections", 0) < 0:
            bad.append(f"links: sections is how many whole timed sections are there, got {str(x['sections'])[:20]}")
    for x in a.get("question_formats", []):
        if not isinstance(x, dict) or not x.get("name") or x.get("here") not in ("yes", "partly", "no") or (x["here"] != "yes" and not x.get("note")):
            bad.append(f"question_formats: each is {{name, here: yes|partly|no, note}}, and note is needed unless yes. Got {str(x)[:80]}")
    for x in a.get("know", []):
        if not isinstance(x, dict) or not x.get("text") or not re.match(r"https?://", str(x.get("url"))):
            bad.append(f"know: each is {{text, url, read}}, the url being where the makers say it. Got {str(x)[:80]}")
            continue
        try:
            x.get("read") is None or date.fromisoformat(x["read"])
        except (TypeError, ValueError):
            bad.append("know: read is the day it was checked, YYYY-MM-DD")
    if any(not isinstance(x, str) for k in ("aliases", "missing") for x in a.get(k, [])):
        bad.append("aliases and missing are lists of text")
    scale = exam.get("scale") or {}
    if scale.get("kind", "points") not in SCALES:
        bad.append(f"scale.kind must be one of {', '.join(SCALES)}")
    elif scale.get("kind", "points") == "points" and not all(isinstance(scale.get(k), (int, float)) for k in ("min", "max")):
        bad.append("scale needs min and max, or kind pass_fail or none")
    if bad:
        raise ExamPackError(f"{where}: " + "; ".join(bad))
    return a


ORDERS = ("mixed", "easy_first", "listed", "blocks", "first")
TEST_ORDERS = ("fixed", "any", "chosen")        # any: the real one deals it and says nothing beforehand. chosen: the candidate picks
PART = {"name", "types", "kinds", "not_kinds", "formats", "not_formats", "genres", "sets", "each", "near", "questions", "by_topic"}


def _timed(exam: dict[str, Any], where: str, type_ids: set[str]) -> dict[str, Any] | None:
    """Check `shape` on each block and `full_test`: every id is known, and the parts can add up to the questions a real section has."""
    bad: list[str] = []
    pair = lambda v: isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) for x in v) and 0 <= v[0] <= v[1]  # noqa: E731
    for s in exam["sections"]:
        for b in s["blocks"]:
            sh = b.get("shape")
            if sh is None:
                continue
            at = f"{s['id']}, {b['name']}: shape"
            if not sh.get("says") or sh.get("order", "mixed") not in ORDERS or not sh.get("parts"):
                bad.append(f"{at} needs says, parts and an order from {', '.join(ORDERS)}")
                continue
            lo = hi = 0
            for p in sh["parts"]:
                if not p.get("name") or set(p) - PART or any(k in p and not pair(p[k]) for k in ("sets", "each", "near", "questions")) or "sets" in p and "each" not in p:
                    bad.append(f"{at}: a part is {{name, sets and each, or questions}} with [least, most], got {str(p)[:90]}")
                    break
                if unknown := set(p.get("types") or []) - type_ids:
                    bad.append(f"{at}: unknown type {', '.join(sorted(unknown))}")
                sets, each, q = p.get("sets") or [0, b["questions"]], p.get("each") or [1, 1], p.get("questions") or [0, b["questions"]]
                lo, hi = lo + max(q[0], sets[0] * each[0]), hi + min(q[1], sets[1] * each[1])
            else:
                if not lo <= b["questions"] <= hi:
                    bad.append(f"{at} adds up to {lo} to {hi} questions, and the block has {b['questions']}")
    plan = exam.get("full_test")
    if plan is not None:
        ids, parts = {s["id"] for s in exam["sections"]}, plan.get("parts") or []
        named = [x for p in parts for x in ([p["section"]] if isinstance(p.get("section"), str) else p.get("section") or [None])]
        if not parts or set(named) - ids or plan.get("order", "fixed") not in TEST_ORDERS:
            bad.append(f"full_test needs parts with known sections and an order from {', '.join(TEST_ORDERS)}")
        if not (plan.get("sims_share") is None or isinstance(plan["sims_share"], float) and 0 < plan["sims_share"] < 1):
            bad.append("full_test.sims_share is the simulations' part of the score, between 0 and 1")
        if any(not isinstance(x.get("minutes"), int) or not 0 < x.get("after", 0) < len(parts) for x in plan.get("breaks") or []):
            bad.append("full_test.breaks: each is {after, minutes}, after a section that is not the last")
    if bad:
        raise ExamPackError(f"{where}: " + "; ".join(bad))
    return plan


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ExamPackError(f"Missing required exam pack file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ExamPackError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ExamPackError(f"Expected JSON object in {path}")
    return data


def validate_exam_dir(pack_dir: Path, on: str | None = None) -> ExamPack:
    """Load and validate an exam pack directory. `on` is the test date, for a test whose format changes."""
    if not pack_dir.is_dir():
        raise ExamPackError(f"Exam pack directory not found: {pack_dir}")

    exam = _read_json(pack_dir / "exam.json")
    for f in sorted(exam.get("formats") or [], key=lambda f: f["from"]):
        if on and f["from"] <= on:
            exam |= {k: v for k, v in f.items() if k != "from"}
    types_obj = _read_json(pack_dir / "types.json")
    causes_obj = _read_json(pack_dir / "causes.json")
    sources_path = pack_dir / "sources.md"
    if not sources_path.exists() or not sources_path.read_text(encoding="utf-8").strip():
        raise ExamPackError(f"Missing or empty sources.md in {pack_dir}")
    sources_md = sources_path.read_text(encoding="utf-8")

    for req in ("id", "name", "full_name", "scale", "sections", "test_day_timer"):
        if req not in exam:
            raise ExamPackError(f"{pack_dir / 'exam.json'} missing required key {req!r}")

    exam_id = str(exam["id"]).strip().lower()
    if exam_id != pack_dir.name.lower():
        raise ExamPackError(f"Exam id {exam_id!r} must match directory name {pack_dir.name!r}")

    sections = exam["sections"]
    if not isinstance(sections, list) or not sections:
        raise ExamPackError(f"{exam_id}: sections must be a non-empty list")
    sec_ids: set[str] = set()
    for s in sections:
        for k in ("id", "name", "short", "scored_questions_per_test", "minutes", "seconds_per_question"):
            if k not in s:
                raise ExamPackError(f"{exam_id}: section missing key {k!r}")
        if s["id"] in sec_ids:
            raise ExamPackError(f"{exam_id}: duplicate section id {s['id']!r}")
        s.setdefault("blocks", [{"name": s["name"], "questions": max(1, round(s.get("questions_per_section") or s["minutes"] * 60 / s["seconds_per_question"])), "minutes": s["minutes"]}])
        sec_ids.add(s["id"])

    types_list = types_obj.get("types")
    if not isinstance(types_list, list) or not types_list:
        raise ExamPackError(f"{exam_id}: types.json must contain a non-empty 'types' list")
    type_ids: set[str] = set()
    for t in types_list:
        for k in ("id", "section", "name", "test_weight"):
            if k not in t:
                raise ExamPackError(f"{exam_id}: question type missing key {k!r}")
        if t["section"] not in sec_ids:
            raise ExamPackError(f"{exam_id}: type {t['id']!r} references unknown section {t['section']!r}")
        if not str(t["id"]).startswith(t["section"] + ".") or str(t["id"]).count(".") != 1:
            raise ExamPackError(f"{exam_id}: type id {t['id']!r} must be its section, a dot and a name: {t['section']}.{t['id'].split('.')[-1]}")
        if float(t["test_weight"]) <= 0:
            raise ExamPackError(f"{exam_id}: type {t['id']!r} test_weight must be > 0")
        if t["id"] in type_ids:
            raise ExamPackError(f"{exam_id}: duplicate type id {t['id']!r}")
        type_ids.add(t["id"])

    for sid in sec_ids:
        sub_path = pack_dir / f"subtypes.{sid}.json"
        subs = _read_json(sub_path) if sub_path.exists() else {}
        for tid, rows in subs.items():
            t = next((t for t in types_list if t["id"] == tid and t["section"] == sid), None)
            if not t:
                raise ExamPackError(f"{sub_path.name}: unknown type {tid!r} for section {sid!r}")
            if len({r["id"] for r in rows}) != len(rows) or not all(r.get("name") for r in rows):
                raise ExamPackError(f"{sub_path.name}: {tid} needs unique ids and a name each")
            t["subtypes"] = rows

    stages = causes_obj.get("stages")
    causes_list = causes_obj.get("causes")
    if not isinstance(stages, list) or not stages:
        raise ExamPackError(f"{exam_id}: causes.json must contain a non-empty 'stages' list")
    if not isinstance(causes_list, list) or not causes_list:
        raise ExamPackError(f"{exam_id}: causes.json must contain a non-empty 'causes' list")
    stage_set = set(stages)
    cause_ids: set[str] = set()
    for c in causes_list:
        for k in ("id", "label", "stage", "sections", "description"):
            if k not in c:
                raise ExamPackError(f"{exam_id}: cause missing key {k!r}")
        if c["stage"] not in stage_set:
            raise ExamPackError(f"{exam_id}: cause {c['id']!r} uses unknown stage {c['stage']!r}")
        for sec in c["sections"]:
            if sec not in sec_ids:
                raise ExamPackError(f"{exam_id}: cause {c['id']!r} references unknown section {sec!r}")
        if c["id"] in cause_ids:
            raise ExamPackError(f"{exam_id}: duplicate cause id {c['id']!r}")
        cause_ids.add(c["id"])

    if not isinstance(exam.get("start", []), list) or set(exam.get("start", [])) - type_ids:
        raise ExamPackError(f"{exam_id}: start is a list of topic ids from types.json")
    # Every section must have at least one type and one cause.
    for sid in sec_ids:
        if not any(t["section"] == sid for t in types_list):
            raise ExamPackError(f"{exam_id}: section {sid!r} has no question types")
        if not any(sid in c["sections"] for c in causes_list):
            raise ExamPackError(f"{exam_id}: section {sid!r} has no miss causes")

    return ExamPack(
        id=exam_id,
        name=str(exam["name"]),
        full_name=str(exam["full_name"]),
        scale=dict(exam["scale"]),
        sections=tuple(sections),
        types=tuple(types_list),
        causes=tuple(causes_list),
        stages=tuple(stages),
        test_day_timer=tuple(exam["test_day_timer"]),
        difficulty_levels=tuple(int(x) for x in exam.get("difficulty_levels", [1, 2, 3, 4])),
        hard_level_min=int(exam.get("hard_level_min", 4)),
        sources_md=sources_md,
        path=pack_dir,
        essay=exam.get("essay"),
        full_test=_timed(exam, exam_id, type_ids),
        about=_about(exam, exam_id),
    )


def exam_search_dirs(extra_dir: Path | None = None) -> list[Path]:
    dirs: list[Path] = []
    if extra_dir and extra_dir.is_dir():
        dirs.append(extra_dir)
    if BUILTIN_EXAMS_DIR.is_dir():
        dirs.append(BUILTIN_EXAMS_DIR)
    return dirs


def list_exams(extra_dir: Path | None = None) -> list[str]:
    found: set[str] = set()
    for base in exam_search_dirs(extra_dir):
        for child in sorted(base.iterdir()):
            if child.is_dir() and (child / "exam.json").exists():
                found.add(child.name.lower())
    return sorted(found)


@lru_cache(maxsize=1)
def built_in() -> frozenset[str]:
    """The exams that ship with the app. They cannot change while it runs, and an import asks for every row."""
    return frozenset(list_exams())


@lru_cache(maxsize=1)
def shown() -> frozenset[str]:
    """The built-in exams a new student is offered. The others stay in the app, for whoever has begun one: data/shown.json brings one back."""
    return frozenset(json.loads((BUILTIN_EXAMS_DIR.parent / "shown.json").read_text(encoding="utf-8")))


@lru_cache(maxsize=512)     # every exam, with and without a test date
def _cached(folder: Path, on: str | None, stamp: tuple[tuple[str, int], ...]) -> ExamPack:
    return validate_exam_dir(folder, on)


def load_exam(exam_id: str, extra_dir: Path | None = None, on: str | date | None = None) -> ExamPack:
    """`on`: the student's test date. Read from disk again only when a file in the pack changed. Treat the result as read only."""
    clean = str(exam_id or "").strip().lower()
    if not clean:
        raise ExamPackError("Exam id is required")
    for base in exam_search_dirs(extra_dir):
        cand = base / clean
        if cand.is_dir() and (cand / "exam.json").exists():
            stamp = tuple(sorted((f.name, f.stat().st_mtime_ns) for f in cand.iterdir()))
            return _cached(cand, str(on)[:10] if on else None, stamp)
    available = ", ".join(list_exams(extra_dir))
    raise ExamPackError(f"Unknown exam {exam_id!r} (available: {available})")
