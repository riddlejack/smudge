"""Results-only connectors for prep sites. One folder per site:

    site.json       {"format": 1, "id", "name", "url", "exams": ["gre"], "run": ["python3", "connector.py"], "topics": {"<their name>": "<our type id>"}}
    connector.py    any program. It gets {"since": <time or null>, "exam": "gre"} on stdin and prints one JSON result per line

A result: {"id", "topic", "correct", "at"} and, when known, "given", "key", "seconds", "difficulty", "timed", "url", "set".

The rule is in code, not in good intentions: a line with any other field is refused, and so is text long enough to be a question. What
the site sells stays on the site. A connector only reads: it must never answer, reset or mark anything there. Signing in is the
connector's own business, with the student's own account; this program never sees a password or cookie.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from smudge.contract import ContractError, iso_utc
from smudge.exams import load_exam

FIELDS = {"id", "topic", "correct", "at", "given", "key", "seconds", "difficulty", "timed", "url", "set"}
LIMITS = {"id": 80, "topic": 80, "given": 40, "key": 40, "url": 500, "set": 80}
MAX_LINES = 50_000


class SiteError(ContractError):
    pass


def load(folder: Path) -> dict[str, Any]:
    try:
        s = json.loads((folder / "site.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SiteError(f"{folder.name}: site.json could not be read ({e})") from None
    bad = [k for k, t in (("id", str), ("name", str), ("url", str), ("exams", list), ("run", list), ("topics", dict)) if not s.get(k) or not isinstance(s[k], t)]
    if s.get("format") != 1 or bad:
        raise SiteError(f"{folder.name}: site.json needs format 1 and {', '.join(bad) or 'nothing else'}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", s["id"]):
        raise SiteError("id is lower case letters, digits and dashes")
    for t in s["topics"].values():
        if not any(t in load_exam(e).type_by_id for e in s["exams"]):
            raise SiteError(f"topic {t!r} is not a question type of {', '.join(s['exams'])}")
    return s | {"folder": folder.resolve()}


def check_line(r: Any, site: dict[str, Any]) -> list[str]:
    if not isinstance(r, dict):
        return ["not an object"]
    out = [f"{k} is not a result. Only {', '.join(sorted(FIELDS))}" for k in sorted(set(r) - FIELDS)]
    out += [f"{k} is missing" for k in ("id", "topic", "correct", "at") if r.get(k) in (None, "")]
    out += [f"{k} is too long to be a {k}. Never send question text" for k, n in LIMITS.items() if len(str(r.get(k) or "")) > n or "\n" in str(r.get(k) or "")]
    if not isinstance(r.get("correct"), bool):
        out.append("correct is true or false")
    if r.get("topic") and r["topic"] not in site["topics"]:
        out.append(f"topic {str(r['topic'])[:80]!r} is not in site.json")
    if r.get("seconds") is not None and (isinstance(r["seconds"], bool) or not isinstance(r["seconds"], (int, float)) or not 0 <= r["seconds"] <= 36_000):
        out.append("seconds is a number")
    try:
        if datetime.fromisoformat(str(r.get("at")).replace("Z", "+00:00")).tzinfo is None:
            out.append("at needs a time zone, such as 2026-12-01T10:00:00Z")
    except ValueError:
        out.append("at is a time, such as 2026-12-01T10:00:00Z")
    return out


def run(site: dict[str, Any], exam: str, since: str | None = None, timeout: float = 300) -> tuple[list[dict[str, Any]], list[str]]:
    """Start the program and read its lines. Returns (good results, what was wrong). Nothing is saved."""
    if exam not in site["exams"]:
        raise SiteError(f"{site['name']} has no {exam.upper()} here.")
    cmd = [sys.executable if site["run"][0] in ("python", "python3") else site["run"][0], *site["run"][1:]]
    env = {k: v for k, v in os.environ.items() if not k.endswith(("_API_KEY", "_TOKEN"))} | {"PYTHONUTF8": "1"}         # the site needs none of ours
    try:
        p = subprocess.Popen(cmd, cwd=site["folder"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    except OSError as e:
        raise SiteError(f"{site['name']} did not start: {e}") from None
    err: list[str] = []
    reader = threading.Thread(target=lambda: err.extend(p.stderr), daemon=True)                   # type: ignore[arg-type]
    timer = threading.Timer(timeout, p.kill)
    reader.start(), timer.start()
    good, bad = [], []
    try:
        try:
            p.stdin.write(json.dumps({"since": since, "exam": exam}) + "\n")                      # type: ignore[union-attr]
            p.stdin.close()                                                                       # type: ignore[union-attr]
        except OSError:                                                                           # it did not wait for its line
            pass
        for n, line in enumerate(p.stdout, 1):                                                    # type: ignore[arg-type]
            if n > MAX_LINES:
                p.kill()
                raise SiteError(f"{site['name']} sent more than {MAX_LINES} lines.")
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                bad.append(f"line {n}: not JSON")
                continue
            why = check_line(r, site)
            bad.append(f"line {n}: {'; '.join(why)}") if why else good.append(r)
        code = p.wait()
    finally:
        timer.cancel()
        if p.poll() is None:
            p.kill()
        p.wait()
        reader.join(2)
        p.stdout.close(), p.stderr.close()                                                        # type: ignore[union-attr]
    if code:
        raise SiteError(f"{site['name']} stopped: {(err or ['no reason given'])[-1].strip()[:300]}")
    return good, bad


def save(store: Any, site: dict[str, Any], exam: str, results: list[dict[str, Any]]) -> dict[str, int]:
    """Put results in the record as answers from that site. The same result twice counts once."""
    pack = load_exam(exam, store.custom_exams_dir)
    rows = []
    for r in results:
        t = site["topics"][r["topic"]]
        if t not in pack.type_by_id:
            continue
        rows.append({
            "question_id": f"{site['id']}:{r['id']}", "attempt_id": f"{site['id']}:{r['id']}@{r['at']}", "session_id": f"{site['id']}:{r.get('set') or r['at'][:10]}",
            "section": pack.type_by_id[t]["section"], "qtype": t, "difficulty": r.get("difficulty") or 2, "source": site["name"], "source_url": r.get("url"),
            "answer_key": r.get("key"), "answered_at": r["at"], "given": r.get("given"), "correct": r["correct"],
            "seconds": None if r.get("seconds") is None else round(r["seconds"]), "clock": "section" if r.get("timed") else "untimed",
        })
    from smudge import importer, sets                        # an answer that came in another way, such as a file, is not added again
    with sets.opened(store) as rec:
        old = {r[0] for r in rec.con.execute("SELECT id FROM answers WHERE exam_id = ?", (pack.id,))}
        new = [r for r in rows if r["attempt_id"] not in old]
        have = importer.already(rec, [{"site": site["name"], "scope": r["qtype"], "correct": r["correct"], "given": r["given"], "key": r["answer_key"], "ref": r["question_id"].split(":", 1)[1], "set": None, "section": None,
                                       "at": iso_utc(datetime.fromisoformat(r["answered_at"].replace("Z", "+00:00"))), "day": rec.day(iso_utc(datetime.fromisoformat(r["answered_at"].replace("Z", "+00:00")))).isoformat(), "undated": False} for r in new])
    skip = {new[k]["attempt_id"] for k in have}
    rows = [r for r in rows if r["attempt_id"] not in skip]
    if not rows:
        return {"added": 0, "already": len(skip), "missed": 0}
    out = store.import_records(rows, pack=pack, source=site["name"])
    if out["errors"]:
        raise SiteError("; ".join(f"result {e['row']}: {e['error']}" for e in out["errors"][:3]))
    return {"added": out["added"], "already": out["skipped"] + len(skip), "missed": out["missed"]}


def pull(store: Any, site: dict[str, Any]) -> dict[str, Any]:
    """Everything new since last time, straight into the record."""
    exam = store.active_exam().id
    key = f"site:{site['id']}:{exam}"
    good, bad = run(site, exam, store.get_setting(key))
    out = save(store, site, exam, good) if good else {"added": 0, "already": 0, "missed": 0}
    if good and not bad:                                        # with a bad line, ask for the same stretch again next time
        store.set_setting(key, max(r["at"] for r in good))
    return out | {"unclear": bad}
