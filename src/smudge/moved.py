"""When an exam's topics are renamed, split or merged, old answers follow. The map is data: `moved.json` in the exam's folder (docs/EXAMS.md).

Only the words that name a topic change. Question ids, answers, times and results are never touched. Running it again finds nothing to do.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from smudge.exams import BUILTIN_EXAMS_DIR, ExamPack, ExamPackError, load_exam


def _live(pack: ExamPack) -> set[str]:
    return {t["id"] for t in pack.types} | {f"{t['id']}.{u['id']}" for t in pack.types for u in t.get("subtypes") or []}


def read(pack: ExamPack) -> dict[str, str]:
    """{old topic: new topic}. Empty without a file. A line that would move a topic still in use, or land on one that is not there, is refused."""
    path = pack.path / "moved.json"
    if not path.is_file():
        return {}
    try:
        lines = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=lambda x: x)
    except ValueError as exc:
        raise ExamPackError(f"{path}: {exc}") from exc
    if not isinstance(lines, list) or not all(isinstance(x, tuple) and isinstance(x[1], str) for x in lines):
        raise ExamPackError(f"{path}: must be one object, old topic to new topic")
    live, out, bad = _live(pack), {}, []
    for old, new in lines:
        if old in out:
            bad.append(f"{old} is there twice")
        if old.count(".") not in (1, 2):
            bad.append(f"{old} is not a topic or a sub-topic")
        if old in live:
            bad.append(f"{old} is still a topic")
        if new not in live:
            bad.append(f"{old} goes to {new}, which is not a topic")
        out[old] = new
    bad += [f"{old} needs a line for {old.rpartition('.')[0]} too" for old in out if old.count(".") == 2 and (up := old.rpartition(".")[0]) not in out and up not in live]
    if bad:
        raise ExamPackError(f"{path}: " + "; ".join(bad))
    return out


def new_name(lines: dict[str, str], live: set[str], scope: str | None) -> str | None:
    """Where this topic is now, or None when it has not moved. The sub-topic's own line is read before its topic's."""
    if not scope or scope in live:
        return None
    return lines.get(scope) or (lines.get(scope.rpartition(".")[0]) if scope.count(".") == 2 else None)


def apply(con: sqlite3.Connection, pack: ExamPack) -> int:
    """Move every row that still names an old topic. Returns how many."""
    lines = read(pack)
    if not lines:
        return 0
    live, section, n = _live(pack), {t["id"]: t["section"] for t in pack.types}, 0

    def to(scope: str | None) -> str | None:
        return new_name(lines, live, scope)

    for r in con.execute("SELECT DISTINCT type, subtype FROM questions WHERE exam_id = ?", (pack.id,)).fetchall():
        if new := to(f"{r[0]}.{r[1]}" if r[1] else r[0]):
            type_ = ".".join(new.split(".")[:2])
            n += con.execute("UPDATE questions SET section = ?, type = ?, subtype = ? WHERE exam_id = ? AND type = ? AND subtype IS ?",
                             (section[type_], type_, new[len(type_) + 1:] or None, pack.id, r[0], r[1])).rowcount
    for table in ("sets", "study_tries"):
        for (old,) in con.execute(f"SELECT DISTINCT scope FROM {table} WHERE exam_id = ?", (pack.id,)).fetchall():
            if new := to(old):
                n += con.execute(f"UPDATE {table} SET scope = ? WHERE exam_id = ? AND scope = ?", (new, pack.id, old)).rowcount
    key = f"import_words:{pack.id}"
    if r := con.execute("SELECT value_json FROM settings WHERE key = ?", (key,)).fetchone():
        words = json.loads(r[0])
        if new_words := {w: new for w, t in words.items() if (new := to(t))}:
            n += con.execute("UPDATE settings SET value_json = ? WHERE key = ?", (json.dumps(words | new_words), key)).rowcount
    # These two do not say which exam they are for. A note on a question goes by the question. Otherwise the topic must belong to no other exam.
    for id_, old, exam in con.execute("SELECT n.id, n.topic, q.exam_id FROM notes n LEFT JOIN questions q ON q.id = n.question_id WHERE n.topic IS NOT NULL").fetchall():
        if (exam or pack.id) == pack.id and (new := to(old)) and (exam or not _elsewhere(pack, old)):
            n += con.execute("UPDATE notes SET topic = ? WHERE id = ?", (new, id_)).rowcount
    for id_, raw in con.execute("SELECT id, mapping_json FROM imports WHERE mapping_json IS NOT NULL").fetchall():
        m = json.loads(raw)
        topics: dict[str, Any] = (m.get("values") or {}).get("type") or {} if isinstance(m, dict) else {}
        if new_topics := {w: new for w, t in topics.items() if isinstance(t, str) and (new := to(t)) and not _elsewhere(pack, t)}:
            m["values"]["type"] = topics | new_topics
            n += con.execute("UPDATE imports SET mapping_json = ? WHERE id = ?", (json.dumps(m), id_)).rowcount
    return n


def _elsewhere(pack: ExamPack, scope: str) -> bool:
    """Is this a topic of another exam? Only asked about a row that names a moved topic, so almost never."""
    for d in BUILTIN_EXAMS_DIR.iterdir():
        if d.name != pack.id and (d / "exam.json").is_file():
            other = load_exam(d.name)
            if scope in _live(other) or scope in read(other):
                return True
    return False


def apply_all(con: sqlite3.Connection) -> int:
    return sum(apply(con, load_exam(f.parent.name)) for f in sorted(BUILTIN_EXAMS_DIR.glob("*/moved.json")))
