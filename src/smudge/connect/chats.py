"""Chat exports from Claude and ChatGPT.

read() says what is in a file and saves nothing: the chats stay in memory until the student picks some. keep() saves the picked ones as
threads, the same events our own chats use, so they open and search the same way. Neither company documents its format, so unknown
fields are ignored and a chat that cannot be read is counted, never guessed at. Only the branch the student ended on is kept, and only
what was said: no tool traffic, no hidden reasoning.
"""
from __future__ import annotations

import codecs
import hashlib
import io
import json
import re
import secrets
import time
import zipfile
from datetime import datetime, timezone
from typing import Any, BinaryIO, Iterator

from smudge.db import now_iso
from smudge.exams import list_exams, load_exam

MAX_OPEN = 4_000_000_000         # unzipped, so a zip bomb stops early
HOLD = 3600                      # seconds a read export waits for the student to pick
HELD: dict[str, dict[str, Any]] = {}
LINKS = {"Claude": "https://claude.ai/chat/", "ChatGPT": "https://chatgpt.com/c/"}


class ExportError(ValueError):
    def __init__(self, message: str, fix: str):
        super().__init__(message)
        self.message, self.fix = message, fix


# ---- reading the file ----
def elements(f: BinaryIO, chunk: int = 1 << 20) -> Iterator[Any]:
    """The items of a JSON array, one at a time, so a 1 GB file is never in memory at once."""
    text = codecs.getreader("utf-8-sig")(f, errors="replace")
    dec, buf, pos, seen, size = json.JSONDecoder(), "", 0, 0, chunk
    done = started = False
    while True:
        m = re.compile(r"[\s,]*").match(buf, pos)
        pos = m.end() if m else pos
        if not started and pos < len(buf):
            if buf[pos] != "[":
                raise ExportError("This file is not a list of chats.", "Choose the zip exactly as it was sent to you.")
            started, pos = True, pos + 1
            continue
        if started and pos < len(buf) and buf[pos] == "]":
            return
        if started and pos < len(buf):
            try:
                value, end = dec.raw_decode(buf, pos)
                if end < len(buf) or done:              # a number at the edge could go on
                    yield value
                    pos, size = end, chunk
                    continue
            except ValueError:
                if done:
                    raise ExportError("This file is cut short.", "Download the export again, then choose it here.") from None
        elif done:
            raise ExportError("This file is cut short.", "Download the export again, then choose it here.")
        more = text.read(size)
        seen += len(more)
        if seen > MAX_OPEN:
            raise ExportError("This file is too large to read.", "Export a shorter period, or delete old chats first.")
        done, buf, pos, size = not more, buf[pos:] + more, 0, size * 2


def _lists(data: bytes) -> Iterator[Any]:
    if data[:4] != b"PK\x03\x04":
        yield from elements(io.BytesIO(data))
        return
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ExportError("This zip will not open.", "Download it again, then choose it here.") from None
    names = sorted(n for n in z.namelist() if re.search(r"(^|/)conversations(-\d+)?\.json$", n))
    if not names:
        raise ExportError("There are no chats in this file.", "Choose the zip from Claude or ChatGPT exactly as it was sent to you.")
    for n in names:
        with z.open(n) as f:
            yield from elements(f)


def _when(v: Any) -> str | None:
    try:
        t = datetime.fromtimestamp(float(v), timezone.utc) if isinstance(v, (int, float)) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat(timespec="milliseconds")
    except (ValueError, OverflowError, OSError):
        return None


def _up(by_id: dict[str, Any], leaf: str | None, parent: str) -> list[Any]:
    """From the last message up to the first. Parents only: `children` lists branches the student left."""
    out, seen = [], set()
    while leaf in by_id and leaf not in seen:
        seen.add(leaf)
        out.append(by_id[leaf])
        leaf = by_id[leaf].get(parent)
    return out[::-1]


def _claude(c: dict[str, Any]) -> dict[str, Any]:
    msgs = [m for m in c.get("chat_messages") or [] if isinstance(m, dict)]
    by_id = {m["uuid"]: m for m in msgs if m.get("uuid")}
    if msgs and all(m.get("parent_message_uuid") for m in msgs):
        last = c.get("current_leaf_message_uuid") or max(msgs, key=lambda m: str(m.get("created_at") or "")).get("uuid")
        msgs = _up(by_id, last, "parent_message_uuid") or msgs
    out = []
    for m in msgs:
        said = "\n\n".join(b["text"] for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "text" and b.get("text")) or m.get("text") or ""
        files = [f.get("file_name") for k in ("attachments", "files") for f in m.get(k) or [] if isinstance(f, dict) and f.get("file_name")]
        out.append({"who": "user" if m.get("sender") == "human" else "assistant", "text": said.strip(), "at": _when(m.get("created_at")), "files": files})
    return {"ref": c["uuid"], "title": c.get("name"), "model": c.get("model"), "at": c.get("updated_at") or c.get("created_at"), "messages": out}


def _chatgpt(c: dict[str, Any]) -> dict[str, Any]:
    nodes = {k: v for k, v in c["mapping"].items() if isinstance(v, dict)}
    out, model = [], c.get("default_model_slug")
    for n in _up(nodes, c.get("current_node"), "parent"):
        m = n.get("message") or {}
        who, body, meta = (m.get("author") or {}).get("role"), m.get("content") or {}, m.get("metadata") or {}
        if who not in ("user", "assistant") or body.get("content_type") not in ("text", "multimodal_text") or m.get("recipient") not in (None, "all") \
                or meta.get("is_visually_hidden_from_conversation"):
            continue
        said = "\n\n".join(p for p in body.get("parts") or [] if isinstance(p, str) and p.strip())
        said = re.sub(r"[\ue000-\uf8ff]", "", re.sub(r"\ue200.*?\ue201", "", said))          # their citation marks
        model = meta.get("model_slug") or model
        files = [f.get("name") for f in meta.get("attachments") or [] if isinstance(f, dict) and f.get("name")]
        out.append({"who": who, "text": said.strip(), "at": _when(m.get("create_time")), "files": files})
    return {"ref": c.get("conversation_id") or c["id"], "title": c.get("title"), "model": model, "at": c.get("update_time") or c.get("create_time"), "messages": out}


def _study(exam: str | None) -> Any:
    words = {r"\bLSAT\b", r"\bGRE\b", r"\bGMAT\b", r"\bSAT\b", r"\bACT\b"}
    soft = {"answer choice", "practice question", "practice test", "practice problem", "problem set", "flashcard", "vocab", "quiz me", "study plan", "test date", "question stem"}
    for e in [exam] if exam in list_exams() else []:
        soft |= {t["name"].lower() for t in load_exam(e).types if len(t["name"]) > 5}
    hard, easy = re.compile("|".join(sorted(words))), re.compile("|".join(sorted(map(re.escape, soft))))

    def looks(c: dict[str, Any]) -> bool:
        t = " ".join([c["title"], *[m["text"][:2000] for m in c["messages"] if m["who"] == "user"][:4]])
        return bool(hard.search(t) or easy.search(t.lower()))
    return looks


def chat_id(source: str, ref: str) -> str:
    return "x" + hashlib.sha256(f"{source}:{ref}".encode()).hexdigest()[:15]


def read(store: Any, name: str, data: bytes, step: Any = None) -> dict[str, Any]:
    """What is in the file, newest first. Saves nothing."""
    chats, skipped, source = {}, 0, None
    looks = _study((store.get_profile() or {}).get("exam_id"))
    for k, c in enumerate(_lists(data)):
        try:
            c, s = (_chatgpt(c), "ChatGPT") if "mapping" in c else (_claude(c), "Claude") if "chat_messages" in c else (None, None)
            c["messages"] = [m for m in c["messages"] if m["text"] or m["files"]]
            if not any(m["who"] == "user" for m in c["messages"]):
                raise ValueError
        except (TypeError, KeyError, ValueError, AttributeError):
            skipped += 1
            continue
        source = source or s
        first = next((m["text"] for m in c["messages"] if m["who"] == "user" and m["text"]), "")
        c |= {"id": chat_id(s, str(c["ref"])), "source": s, "at": _when(c["at"]) or c["messages"][-1]["at"],
              "title": str(c["title"] or "").strip()[:200] or first[:60] or "Untitled chat", "first": " ".join(first.split())[:160]}
        c["study"] = looks(c)
        chats[c["id"]] = c
        if step and k % 200 == 0:
            step(done=k, note=f"Read {k} chats")
    if not chats:
        raise ExportError("There are no chats in this file.", "Choose the zip from Claude or ChatGPT exactly as it was sent to you.")
    now, eid = time.time(), "i" + secrets.token_hex(6)
    for old in [k for k, v in HELD.items() if now - v["held"] > HOLD] + list(HELD)[:-2]:
        HELD.pop(old, None)                                 # at most three files at once
    HELD[eid] = {"held": now, "source": source, "name": name, "hash": hashlib.sha256(data).hexdigest(), "chats": chats}
    with store.connect() as con:
        have = {r[0] for r in con.execute("SELECT id FROM chats")}
    rows = sorted(chats.values(), key=lambda c: c["at"] or "", reverse=True)
    return {"id": eid, "source": source, "skipped": skipped, "chats": [
        {"id": c["id"], "title": c["title"], "at": c["at"], "messages": len(c["messages"]), "first": c["first"], "study": c["study"], "have": c["id"] in have} for c in rows]}


def events(c: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """A chat as the events our own chats store. Replies in a row are one turn."""
    at, turn = c["at"] or now_iso(), None
    provider = c["source"].lower()
    for k, m in enumerate(c["messages"]):
        at = m["at"] or at
        if m["who"] == "user":
            if turn:
                yield at, {"t": "end", "why": "done"}
            turn = None
            files = [{"id": f"{c['id']}-{k}-{j}", "name": f, "type": "application/octet-stream", "size": 0} for j, f in enumerate(m["files"])]
            yield at, {"t": "user", "id": f"m{k}", "text": m["text"], "at": at} | ({"attachments": files} if files else {})
            continue
        if not turn:
            turn = f"m{k}"
            yield at, {"t": "turn", "id": turn, "thread": c["id"], "provider": provider, "model": c["model"] or "", "at": at}
        if m["text"]:
            yield at, {"t": "text", "id": f"m{k}t", "delta": m["text"]}
    if turn:
        yield at, {"t": "end", "why": "done"}


def keep(store: Any, eid: str, ids: list[str], step: Any = None) -> dict[str, int]:
    """Save the picked chats. A chat already here is replaced by this copy, never doubled."""
    h = HELD.get(eid)
    if not h:
        raise ExportError("That file is no longer open.", "Choose it again.")
    picked = [h["chats"][i] for i in dict.fromkeys(ids) if i in h["chats"]]
    if not picked:
        raise ExportError("No chats are ticked.", "Tick at least one.")
    if step:
        step(total=len(picked), note=f"Saving {len(picked)} chats")
    with store.transaction() as con:                        # all or none, so an undo never meets half an import
        for c in picked:
            src = {"name": c["source"], "url": LINKS[c["source"]] + str(c["ref"]), "import": eid}
            start = next((m["at"] for m in c["messages"] if m["at"]), None) or c["at"] or now_iso()
            con.execute("DELETE FROM chat_events WHERE thread_id = ?", (c["id"],))
            con.execute(
                "INSERT INTO chats(id, title, provider, model, source_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(id) DO UPDATE SET title = excluded.title, model = excluded.model, source_json = excluded.source_json, updated_at = excluded.updated_at",
                (c["id"], c["title"], c["source"].lower(), c["model"] or "", json.dumps(src), start, c["at"] or start))
            con.executemany("INSERT INTO chat_events(thread_id, seq, at, ev_json) VALUES (?, ?, ?, ?)",
                            [(c["id"], n, at, json.dumps(ev, ensure_ascii=False)) for n, (at, ev) in enumerate(events(c), 1)])
        con.execute(
            "INSERT INTO imports(id, kind, source, name, file_hash, state, rows_added, created_at) VALUES (?, 'chats', ?, ?, ?, 'saved', ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET state = 'saved', rows_added = (SELECT count(*) FROM chats WHERE json_extract(source_json, '$.import') = imports.id)",
            (eid, h["source"], h["name"], h["hash"], len(picked), now_iso()))
    return {"threads": len(picked), "notes": 0}


def drop(store: Any, eid: str) -> int:
    """Undo an import: take its chats out again."""
    with store.transaction() as con:
        if not con.execute("UPDATE imports SET state = 'undone' WHERE id = ? AND kind = 'chats' AND state = 'saved'", (eid,)).rowcount:
            raise ExportError("That import is not here.", "Reload the page to see what is.")
        return con.execute("DELETE FROM chats WHERE json_extract(source_json, '$.import') = ?", (eid,)).rowcount


def kept(store: Any) -> list[dict[str, Any]]:
    with store.connect() as con:
        rows = con.execute(
            "SELECT i.id, i.source, i.created_at, count(c.id) AS n FROM imports i LEFT JOIN chats c ON json_extract(c.source_json, '$.import') = i.id"
            " WHERE i.kind = 'chats' AND i.state = 'saved' GROUP BY i.id HAVING n > 0 ORDER BY i.created_at DESC").fetchall()
    return [{"id": r["id"], "source": r["source"], "threads": r["n"], "imported_at": r["created_at"]} for r in rows]
