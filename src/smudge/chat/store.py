"""Threads, events and files in SQLite. Every event is a row, so a reload replays the thread.

The host gives `connect` and `transaction` (context managers that yield a sqlite3 connection with Row rows).
A host whose own migrations do not make these tables calls `create(con)` once.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (
    id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT 'New chat', provider TEXT NOT NULL, model TEXT NOT NULL, effort TEXT, status TEXT NOT NULL DEFAULT 'idle',
    session_ref TEXT, last_screen TEXT, about_json TEXT, side_of_json TEXT, skills_json TEXT NOT NULL DEFAULT '[]', source_json TEXT,
    unread INTEGER NOT NULL DEFAULT 0, archived_at TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_events (thread_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, seq INTEGER NOT NULL, at TEXT NOT NULL, ev_json TEXT NOT NULL, PRIMARY KEY (thread_id, seq)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS chat_sent (thread_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, turn_id TEXT NOT NULL, sent_json TEXT NOT NULL, PRIMARY KEY (thread_id, turn_id));
CREATE TABLE IF NOT EXISTS attachments (id TEXT PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL, size INTEGER NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL);
"""
CARDS = """
CREATE TABLE IF NOT EXISTS chat_cards (
    thread_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, show_id TEXT NOT NULL, spec_json TEXT NOT NULL, title TEXT, picked_json TEXT, correct INTEGER,
    told INTEGER NOT NULL DEFAULT 0, answered_at TEXT, PRIMARY KEY (thread_id, show_id)
);
ALTER TABLE chats ADD COLUMN titled INTEGER NOT NULL DEFAULT 0;
ALTER TABLE chats ADD COLUMN skills_sent_json TEXT NOT NULL DEFAULT '[]';
"""
COLUMNS = {"title", "provider", "model", "effort", "status", "session_ref", "last_screen", "skills_json", "skills_sent_json", "titled", "unread", "archived_at", "updated_at"}


def create(con: Any) -> None:
    con.executescript(SCHEMA + ("" if any(r[1] == "titled" for r in con.execute("PRAGMA table_info(chats)")) else CARDS))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id(prefix: str) -> str:
    return prefix + secrets.token_hex(8)


def no_key(name: str, args: Any) -> Any:
    """What the page may see of a tool call. A quiz card's answer is not in it: the row above the card opens to its input."""
    if name != "show" or not isinstance(args, dict):
        return args
    spec = args.get("spec")
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except ValueError:
            return {k: v for k, v in args.items() if k != "spec"} if '"key"' in spec else args
    if not isinstance(spec, dict):
        return args
    bare = lambda q: {k: v for k, v in q.items() if k not in ("key", "explanation", "answer", "why")}  # noqa: E731
    return args | {"spec": bare(spec) | ({"question": bare(spec["question"])} if isinstance(spec.get("question"), dict) else {})} if spec.get("kind") == "question" or "question" in spec else args


class ChatStore:
    def __init__(self, connect: Callable[[], Any], transaction: Callable[[], Any]):
        self.connect, self.transaction = connect, transaction

    # ---- threads ----
    def add(self, provider: str, model: str, effort: str | None, title: str | None, about: Any, side_of: Any, skills: list[str]) -> dict[str, Any]:
        tid, at = new_id("c"), now()
        with self.transaction() as con:
            con.execute("INSERT INTO chats(id, title, titled, provider, model, effort, about_json, side_of_json, skills_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (tid, title or "New chat", int(bool(title)), provider, model, effort, json.dumps(about) if about else None, json.dumps(side_of) if side_of else None,
                         json.dumps(skills), at, at))
        return self.row(tid)

    def row(self, tid: str) -> dict[str, Any] | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM chats WHERE id = ?", (tid,)).fetchone()
        return dict(r) if r else None

    def rows(self) -> list[dict[str, Any]]:
        with self.connect() as con:
            return [dict(r) for r in con.execute("SELECT * FROM chats ORDER BY updated_at DESC, id")]

    def set(self, tid: str, **cols: Any) -> None:
        assert cols.keys() <= COLUMNS, cols
        with self.transaction() as con:
            con.execute(f"UPDATE chats SET {', '.join(f'{k} = ?' for k in cols)} WHERE id = ?", (*cols.values(), tid))

    # ---- events ----
    def last_seq(self, tid: str) -> int:
        with self.connect() as con:
            return con.execute("SELECT coalesce(max(seq), 0) FROM chat_events WHERE thread_id = ?", (tid,)).fetchone()[0]

    def put(self, tid: str, rows: list[tuple[int, str, dict[str, Any]]]) -> int:
        """Save events under their numbers. When some are taken, all go after the last one: returns by how much they moved."""
        with self.transaction() as con:
            last = con.execute("SELECT coalesce(max(seq), 0) FROM chat_events WHERE thread_id = ?", (tid,)).fetchone()[0]
            by = max(0, last + 1 - rows[0][0])
            rows = [(s + by, at, ev) for s, at, ev in rows]
            con.executemany("INSERT INTO chat_events VALUES (?, ?, ?, ?)", [(tid, s, at, json.dumps(ev, ensure_ascii=False)) for s, at, ev in rows])
        return by

    def events(self, tid: str, after: int = 0) -> list[tuple[int, dict[str, Any]]]:
        with self.connect() as con:
            out = [(r[0], json.loads(r[1])) for r in con.execute("SELECT seq, ev_json FROM chat_events WHERE thread_id = ? AND seq > ? ORDER BY seq", (tid, after))]
        return [(s, ev | {"input": no_key(ev["name"], ev["input"])} if ev["t"] == "tool" and "input" in ev else ev) for s, ev in out]       # also chats saved before the key was kept out

    def open_turns(self) -> list[str]:
        """Threads whose last reply never closed: the app was quit in the middle of it."""
        with self.connect() as con:
            return [r[0] for r in con.execute("SELECT id FROM chats WHERE status IN ('running', 'needs-you')")]

    # ---- what was sent ----
    def put_sent(self, tid: str, turn: str, sent: dict[str, Any]) -> None:
        with self.transaction() as con:
            con.execute("INSERT OR REPLACE INTO chat_sent VALUES (?, ?, ?)", (tid, turn, json.dumps(sent, ensure_ascii=False)))

    def sent(self, tid: str, turn: str) -> dict[str, Any] | None:
        with self.connect() as con:
            r = con.execute("SELECT sent_json FROM chat_sent WHERE thread_id = ? AND turn_id = ?", (tid, turn)).fetchone()
        return json.loads(r[0]) if r else None

    # ---- question cards: the key stays here until the person answers ----
    def put_card(self, tid: str, show_id: str, spec: dict[str, Any], title: str | None) -> None:
        with self.transaction() as con:
            con.execute("INSERT INTO chat_cards(thread_id, show_id, spec_json, title) VALUES (?, ?, ?, ?)", (tid, show_id, json.dumps(spec, ensure_ascii=False), title))

    def card(self, tid: str, show_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM chat_cards WHERE thread_id = ? AND show_id = ?", (tid, show_id)).fetchone()
        return dict(r) | {"spec": json.loads(r["spec_json"])} if r else None

    def answer_card(self, tid: str, show_id: str, picked: Any, correct: bool | None) -> bool:
        with self.transaction() as con:
            return con.execute("UPDATE chat_cards SET picked_json = ?, correct = ?, answered_at = ? WHERE thread_id = ? AND show_id = ? AND answered_at IS NULL",
                               (json.dumps(picked), None if correct is None else int(correct), now(), tid, show_id)).rowcount > 0

    def untold(self, tid: str) -> list[dict[str, Any]]:
        """Cards answered since the model last heard. Marks them told."""
        with self.transaction() as con:
            rows = [dict(r) for r in con.execute("SELECT * FROM chat_cards WHERE thread_id = ? AND answered_at IS NOT NULL AND told = 0 ORDER BY answered_at", (tid,))]
            con.execute("UPDATE chat_cards SET told = 1 WHERE thread_id = ? AND answered_at IS NOT NULL", (tid,))
        return [r | {"spec": json.loads(r["spec_json"])} for r in rows]

    # ---- files ----
    def add_file(self, fid: str, name: str, type_: str, size: int, path: str) -> None:
        with self.transaction() as con:
            con.execute("INSERT INTO attachments VALUES (?, ?, ?, ?, ?, ?)", (fid, name, type_, size, path, now()))

    def file(self, fid: str) -> dict[str, Any] | None:
        with self.connect() as con:
            r = con.execute("SELECT * FROM attachments WHERE id = ?", (fid,)).fetchone()
        return dict(r) if r else None


def merged(events: list[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Events for a page that is loading: runs of text become one, so a long thread opens at once."""
    out: list[dict[str, Any]] = []
    for seq, ev in events:
        last = out[-1]["ev"] if out else None
        if last and ev["t"] == last["t"] and ev["t"] in ("text", "think") and ev["id"] == last["id"] and not last.get("done"):
            out[-1] = {"seq": seq, "ev": last | ev | {"delta": last.get("delta", "") + ev.get("delta", "")}}
        else:
            out.append({"seq": seq, "ev": ev})
    return out
