"""Official tests on this computer: fetch, save, list, remove and score."""
from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any

from smudge import jobs
from smudge.db import now_iso
from smudge.jobs import Job, JobError
from smudge.official import catalogue, fetch
from smudge.official.common import Parsed, Unreadable
from smudge.official.pdf import NoReader


def folder(store: Any, sid: str) -> Path:
    return store.data_dir / "official" / sid


def _row(store: Any, sid: str) -> dict[str, Any]:
    with store.connect() as con:
        r = con.execute("SELECT * FROM sources WHERE id = ?", (sid,)).fetchone()
    return dict(r) | {"detail": json.loads(r["detail_json"])} if r else {"state": "none", "detail": {}, "error": None}


def _set(con: Any, src: dict[str, Any], state: str, detail: dict[str, Any], error: dict[str, Any] | None = None, at: str | None = None) -> None:
    con.execute("INSERT INTO sources(id, exam_id, state, path, detail_json, error, fetched_at) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET state = excluded.state,"
                " detail_json = excluded.detail_json, error = excluded.error, fetched_at = COALESCE(excluded.fetched_at, fetched_at)",
                (src["id"], src["exam"], state, f"official/{src['id']}", json.dumps(detail), json.dumps(error) if error else None, at))


def public(store: Any, src: dict[str, Any]) -> dict[str, Any]:
    """The OfficialSource shape in web/src/api/types.ts."""
    row = _row(store, src["id"])
    state, job, error = row["state"], row["detail"].get("job"), json.loads(row["error"]) if row["error"] else None
    if state == "fetching":
        j = jobs.get(store, job) if job else None
        if not j or j["state"] != "running":
            state, error = "failed", (j or {}).get("error") or {"message": "It stopped before it finished.", "fix": "Try again."}
    return {
        "id": src["id"], "exam": src["exam"], "name": src["name"], "publisher": src["publisher"], "what": src["what"], "how": "fetch" if src.get("files") else "link", "url": src["url"],
        "terms_url": src["terms_url"], "state": state, "job": job if state == "fetching" else None, "questions": row["detail"].get("questions", 0) if state == "ready" else 0, "error": error, "when": src["when"],
        "log": src.get("log", []), "dropped": row["detail"].get("dropped", []) if state == "ready" else [],
    }


def begin(store: Any, src: dict[str, Any], given: dict[str, bytes] | None = None) -> str:
    """Start the job, or return the one already running, so a double tap downloads once."""
    now = public(store, src)
    if now["state"] == "fetching":
        return str(now["job"])
    ready = now["state"] == "ready"

    def work(job: Job) -> dict[str, Any]:
        try:
            files = given or _download(src, job)
            job.step(note="Reading the questions")
            parsed = catalogue.parse(src, files)
            if len(parsed.items) < parsed.expected * 0.9:
                raise JobError(f"Only {len(parsed.items)} of {parsed.expected} questions could be read, so nothing was added.", f"{src['publisher']} may have changed the file. Open it from the link instead.")
            save(store, src, files, parsed)
            return {"source": src["id"], "test_id": src["id"], "questions": len(parsed.items), "dropped": parsed.dropped}
        except (Unreadable, NoReader, JobError) as e:
            fix = getattr(e, "fix", None) or ("Install it with: pip install pypdfium2" if isinstance(e, NoReader) else f"Check that it is {src['publisher']}'s {src['name']}.")
            with store.transaction() as con:
                old = _row(store, src["id"])["detail"]
                _set(con, src, "ready" if ready else "failed", old, None if ready else {"message": str(e), "fix": fix})
            raise JobError(str(e), fix) from e

    if not ready:
        with store.transaction() as con:
            _set(con, src, "fetching", {})
    jid = jobs.start(store, "source", work)
    with store.transaction() as con:                # the job may already be done: only fill in the id of one still running
        con.execute("UPDATE sources SET detail_json = json_set(detail_json, '$.job', ?) WHERE id = ? AND state = 'fetching'", (jid, src["id"]))
    return jid


def _download(src: dict[str, Any], job: Job) -> dict[str, bytes]:
    out = {}
    for i, (part, url) in enumerate(src["files"].items()):
        said = f"Downloading from {src['publisher']}" + (f", file {i + 1} of {len(src['files'])}" if len(src["files"]) > 1 else "")
        last = [0]

        def step(done: int, total: int | None) -> None:
            if done - last[0] > 500_000 or done == total:
                last[0] = done
                job.step(done=done, total=total, note=said)
        out[part] = fetch.get(url, src["hosts"], src["publisher"], step)
    return out


def from_upload(store: Any, src: dict[str, Any], name: str, raw: bytes) -> dict[str, bytes] | int:
    """The files for this source, or how many are still missing. A test in several Word files can come one by one, or as a zip."""
    want = list(src["files"])
    if len(want) == 1:
        return {want[0]: raw}
    found: dict[str, bytes] = {}

    def take(n: str, data: bytes) -> None:
        part = next((p for p in want if re.search({"key": r"key|answer"}.get(p, p), n, re.I)), None)
        if part:
            found[part] = data
    hold = folder(store, src["id"]) / "parts"
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if "word/document.xml" in z.namelist():
                take(name, raw)
            else:
                for i in z.infolist():
                    if i.filename.lower().endswith(".docx") and i.file_size < fetch.LIMIT:
                        take(i.filename.rsplit("/", 1)[-1], z.read(i))
    except zipfile.BadZipFile:
        pass
    if not found:
        raise Unreadable(f"That file is not one of this test's. It has {len(want)}: {', '.join(want)}.")
    hold.mkdir(parents=True, exist_ok=True)
    for p, data in found.items():
        (hold / f"{p}.docx").write_bytes(data)
    have = {p: (hold / f"{p}.docx").read_bytes() for p in want if (hold / f"{p}.docx").is_file()}
    if len(have) < len(want):
        return len(want) - len(have)
    shutil.rmtree(hold)
    return have


def save(store: Any, src: dict[str, Any], files: dict[str, bytes], parsed: Parsed) -> None:
    home = folder(store, src["id"])
    (home / "files").mkdir(parents=True, exist_ok=True)
    for part, raw in files.items():
        (home / f"{part}{'.pdf' if raw[:4] == b'%PDF' else '.docx'}").write_bytes(raw)
    for name, raw in parsed.images.items():
        (home / "files" / name).write_bytes(raw)
    bodies = {p["id"]: p.get("body") or "" for p in parsed.passages}
    with store.transaction() as con:
        for p in parsed.passages:
            store.put_passage(con, p)
        for it in parsed.items:
            store.put_item(con, it, bodies.get(it.get("passage") or "", ""), test_id=parsed.id)
        con.execute("UPDATE questions SET retired_at = NULL WHERE test_id = ? AND id IN (SELECT value FROM json_each(?))", (parsed.id, json.dumps([i["id"] for i in parsed.items])))
        con.execute("INSERT INTO tests(id, exam_id, name, source_id, sections_json, scale_json, reserve, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, ?) ON CONFLICT(id) DO UPDATE SET"
                    " name = excluded.name, sections_json = excluded.sections_json, scale_json = excluded.scale_json",
                    (parsed.id, parsed.exam, f"{src['publisher']} {parsed.name}", src["id"], json.dumps(parsed.sections), json.dumps(parsed.scale) if parsed.scale else None, now_iso()))
        _set(con, src, "ready", {"questions": len(parsed.items), "dropped": parsed.dropped, "skipped": parsed.skipped}, at=now_iso())


def remove(store: Any, src: dict[str, Any]) -> None:
    """The file and every question not yet met go. Answered ones stay, so the record still makes sense, but are not dealt again."""
    with store.transaction() as con:
        met = "SELECT question_id FROM answers UNION SELECT question_id FROM cards UNION SELECT question_id FROM exposures WHERE question_id IS NOT NULL"
        con.execute(f"DELETE FROM questions WHERE test_id = ? AND id NOT IN ({met})", (src["id"],))
        con.execute("UPDATE questions SET retired_at = ? WHERE test_id = ?", (now_iso(), src["id"]))
        con.execute("DELETE FROM passages WHERE id LIKE ? AND id NOT IN (SELECT passage_id FROM questions WHERE passage_id IS NOT NULL)", (f"{src['id']}-%",))
        con.execute("DELETE FROM tests WHERE id = ?", (src["id"],))
        con.execute("DELETE FROM sources WHERE id = ?", (src["id"],))
        left = json.dumps([list(r) for r in con.execute("SELECT stem, choices_json FROM questions WHERE test_id = ?", (src["id"],))]
                          + [r[0] for r in con.execute("SELECT body FROM passages WHERE id LIKE ?", (f"{src['id']}-%",))])
    home = folder(store, src["id"])
    for f in home.glob("*"):
        if f.is_file():
            f.unlink()
    shutil.rmtree(home / "parts", ignore_errors=True)
    for f in (home / "files").glob("*"):
        if f"/{f.name})" not in left:               # an answered question keeps its picture
            f.unlink()
    for d in (home / "files", home):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()


def taken(con: Any, test_id: str) -> dict[str, list[str]]:
    """{section id: questions right on the clock}, from the first finished run of each section. A retake is of questions already seen, so it never moves the score."""
    out = {}
    for r in con.execute("SELECT test_section, set_id FROM sections WHERE test_id = ? AND state = 'done' ORDER BY started_at", (test_id,)):
        if r["test_section"] in out:
            continue
        out[r["test_section"]] = [x[0] for x in con.execute("SELECT question_id FROM answers WHERE set_id = ? AND correct = 1 AND mode != 'blind'", (r["set_id"],))]
    return out


def score(con: Any, test_id: str, right: dict[str, list[str]] | None = None) -> dict[str, Any] | None:
    """The publisher's own score for a whole official test, from which questions were right. Never for our own questions.

    None without a score table or before enough sections are done. {"total": 163, "sections": {}, "low": 120, "high": 180}; ACT also has a score per section."""
    r = con.execute("SELECT scale_json, sections_json FROM tests WHERE id = ?", (test_id,)).fetchone()
    scale = json.loads(r["scale_json"] or "null") if r else None
    if not scale:
        return None
    right = taken(con, test_id) if right is None else right
    ids = [s["id"] for s in json.loads(r["sections_json"])]
    if scale["kind"] == "total":
        if set(ids) - set(right):
            return None
        return {"total": scale["table"].get(str(sum(len(set(right[i])) for i in ids))), "sections": {}, "low": scale["low"], "high": scale["high"]}
    each = {i: scale["sections"][i]["table"].get(str(len(set(right[i]) - set(scale["sections"][i]["not_scored"])))) for i in ids if i in right}
    need = scale["total"]["of"]
    total = None if set(need) - set(each) else int(sum(each[i] for i in need) / len(need) + 0.5)
    return {"total": total, "sections": each, "low": scale["low"], "high": scale["high"]} if each else None
