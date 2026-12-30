"""The database: one SQLite file outside the repo, and the migrations that build it.

Migrations are SQL files in migrations/, applied once each in name order and remembered by name. To change the schema, add a
file. Never edit one that has shipped. Each lane has its own numbers (docs/OWNERS.md), so two people never touch one file.
"""
from __future__ import annotations

import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def open_db(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(path), timeout=15.0)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("PRAGMA synchronous = NORMAL")
        con.execute("PRAGMA foreign_keys = ON")
    except sqlite3.Error:
        con.close()                                 # not a database. Left open, Windows would not let `restore` move the file
        raise
    return con


@contextmanager
def transaction(path: Path) -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE, commit on success, roll back on any error. Use it for every read-then-write."""
    con = open_db(path)
    con.isolation_level = None
    try:
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
        except BaseException:
            con.execute("ROLLBACK")
            raise
        con.execute("COMMIT")
    finally:
        con.close()


def applied(con: sqlite3.Connection) -> set[str]:
    con.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, at TEXT NOT NULL)")
    done = {r[0] for r in con.execute("SELECT name FROM schema_migrations")}
    if not done and con.execute("SELECT 1 FROM sqlite_master WHERE name = 'schema_meta'").fetchone():
        done = {"001_first"}                    # a 0.1 database: its one migration already ran
        con.execute("INSERT INTO schema_migrations VALUES ('001_first', ?)", (now_iso(),))
        con.execute("DROP TABLE schema_meta")
        con.commit()
    return done


KEEP_COPIES = 7


def copies(path: Path) -> list[Path]:
    """The daily copies of this file, newest first."""
    return sorted((path.parent / "backups").glob(f"{path.stem}-*.db"), reverse=True)


def back_up(path: Path) -> Path | None:
    """One copy a day, the last seven kept. None when today's is there already."""
    to = path.parent / "backups" / f"{path.stem}-{datetime.now().date().isoformat()}.db"
    if to.exists():
        return None
    to.parent.mkdir(exist_ok=True)
    part = to.with_suffix(".part")
    src, dst = sqlite3.connect(str(path)), sqlite3.connect(str(part))
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    part.replace(to)
    for old in copies(path)[KEEP_COPIES:]:
        old.unlink(missing_ok=True)
    return to


def restore(path: Path) -> tuple[Path | None, Path | None]:
    """(where the old file went, the copy now in its place). Nothing is deleted. No copy: the next start makes a new record."""
    aside = path.with_name(f"{path.stem}-set-aside-{datetime.now():%Y%m%d-%H%M%S}.db")
    had = path.exists()
    if had:
        path.rename(aside)
    for tail in ("-wal", "-shm"):                               # they belong to the file that moved
        w = Path(f"{path}{tail}")
        if w.exists():
            w.rename(f"{aside}{tail}")
    best = next(iter(copies(path)), None)
    if best:
        shutil.copyfile(best, path)
    return aside if had else None, best


def migrate(path: Path, folder: Path = MIGRATIONS_DIR) -> list[str]:
    """Bring the file up to date. Each migration is one transaction, so a failure leaves the last good version."""
    con = open_db(path)
    ran: list[str] = []
    try:
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("PRAGMA legacy_alter_table = ON")      # renames must not rewrite other tables' references
        done = applied(con)
        con.commit()
        for f in sorted(folder.glob("*.sql")):
            if f.stem in done:
                continue
            sql = f.read_text(encoding="utf-8")
            try:
                con.executescript(f"BEGIN IMMEDIATE;\n{sql}\nINSERT INTO schema_migrations VALUES ('{f.stem}', '{now_iso()}');\nCOMMIT;")
            except sqlite3.Error:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                if f.stem in {r[0] for r in con.execute("SELECT name FROM schema_migrations")}:
                    continue                    # another process got there first
                raise
            ran.append(f.stem)
        bad = con.execute("PRAGMA foreign_key_check").fetchall()
        if bad:
            raise sqlite3.IntegrityError(f"{len(bad)} broken references after migrating")
    finally:
        con.close()
    return ran
