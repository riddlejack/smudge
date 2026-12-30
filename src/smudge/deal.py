"""The dealer. A set never repeats a question by surprise.

What a question *is* (its family) and what the student has *met* (exposures) are facts in the database. Every Start button is an intent that reads
those facts and never bends them. `new` deals only families never met. Too few? It deals fewer and says what is next. A question met before
can appear only under another intent, and its card says when.

`Bank.pool` is behind both the number on a button and the set it deals, so the two cannot disagree.
"""
from __future__ import annotations

import json
import random
import secrets
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Any, Iterable

from smudge.contract import iso_utc
from smudge.exams import ExamPack

REDO_AFTER = timedelta(days=2)      # a miss rests two days before it is due
HOLD = timedelta(hours=24)          # an open set keeps its unshown cards for a day, then they are new again
KEEP_TIMED = 2                      # new questions of a topic that only a timed section deals, until one there is right: without them a gap could never close
KEEP_FROM = 12                      # ten answers make a rate, so a topic with fewer ideas than this keeps nothing back


@dataclass(slots=True)
class Q:
    id: str
    family: str
    passage: str | None
    section: str
    type: str
    subtype: str | None
    difficulty: int
    test: str | None
    row: int = 0                    # its place in the pack, so a passage's questions stay in the order they were written
    kind: str | None = None         # its passage's kind: prose, paired, tabs
    genre: str = ""                 # what its passage's title opens with: "Literary narrative: The Second Drum"
    format: str = "one"             # how it is answered. The GRE's comparisons are told apart by their choices


@dataclass(slots=True)
class Met:
    at: str                         # last time on screen
    answered: str | None = None     # last time answered
    ok: bool | None = None
    last: str | None = None         # the question id answered then


def in_scope(q: Any, scope: str | None) -> bool:
    return not scope or scope in (q.section, q.type) or bool(q.subtype) and scope == f"{q.type}.{q.subtype}"


def keep_whole(untaken: list[str], days_left: int | None) -> set[str]:
    """Which untaken full tests stay out of drills: the newest ones there is time to sit, not every one."""
    if days_left is not None and days_left < 0:
        return set()
    return set(untaken[: 2 if days_left is None else min(6, max(2, round(days_left / 7)))])


class Bank:
    """One exam's questions and what the student has met, read once. Cheap enough to build per request."""

    def __init__(self, con: sqlite3.Connection, pack: ExamPack, now: datetime, test_date: str | None = None):
        self.pack, self.now, exam = pack, now, pack.id
        ours = "family IN (SELECT family FROM questions WHERE exam_id = ? AND playable = 1)"       # results logged from a site cannot be dealt, so they are not read
        self.met: dict[str, Met] = {f: Met(at) for f, at in con.execute(f"SELECT family, max(at) FROM exposures WHERE {ours} GROUP BY family", (exam,))}
        self.seen: set[str] = {r[0] for r in con.execute(f"SELECT DISTINCT question_id FROM exposures WHERE {ours} AND question_id IS NOT NULL", (exam,))}
        # SQLite takes the other columns from the row that holds the max
        for f, at, ok, qid in con.execute(f"SELECT family, max(at), correct, question_id FROM exposures WHERE {ours} AND correct IS NOT NULL GROUP BY family", (exam,)):
            m = self.met[f]
            m.answered, m.ok, m.last = at, bool(ok), qid
        self.questions = [Q(*r) for r in con.execute(
            "SELECT q.id, family, passage_id, section, type, subtype, difficulty, test_id, q.rowid, p.kind, CASE WHEN instr(p.title, ': ') THEN substr(p.title, 1, instr(p.title, ': ') - 1) ELSE '' END,"
            " CASE WHEN choices_json LIKE '%Quantity A is greater%' THEN 'comparison' ELSE json_extract(response_json, '$.kind') END"
            " FROM questions q LEFT JOIN passages p ON p.id = passage_id WHERE q.exam_id = ? AND playable = 1 AND retired_at IS NULL"
            " AND q.id NOT IN (SELECT question_id FROM feedback WHERE kind = 'question' AND resolved_at IS NULL AND question_id IS NOT NULL) ORDER BY q.id", (exam,))]
        self.cut = {r[0] for r in con.execute("SELECT q.passage_id FROM feedback f JOIN questions q ON q.id = f.question_id WHERE f.kind = 'question' AND f.resolved_at IS NULL AND q.passage_id IS NOT NULL")}      # passages with a question reported wrong
        edge = iso_utc(now - HOLD)
        self.held = {r[0] for r in con.execute("SELECT c.family FROM cards c JOIN sets s ON s.id = c.set_id WHERE s.closed_at IS NULL AND s.exam_id = ?"
                                               " AND (s.opened_at > ? OR s.timed = 1) AND s.id NOT IN (SELECT set_id FROM sections WHERE state = 'ready') AND c.answer_id IS NULL AND c.revealed_at IS NULL", (exam, edge))}
        self.saved: set[str] = set()
        for t in con.execute("SELECT id, sections_json FROM tests WHERE exam_id = ? AND id LIKE 'own-%'", (exam,)):      # a full test built here keeps its questions until each section is started
            began = {r[0] for r in con.execute("SELECT test_section FROM sections WHERE test_id = ? AND state != 'ready'", (t["id"],))}
            ids = [q for p in json.loads(t["sections_json"]) if p["id"] not in began for q in p["question_ids"]]
            self.saved |= {r[0] for r in con.execute(f"SELECT family FROM questions WHERE id IN ({','.join('?' * len(ids))})", ids)}
        self.held |= self.saved
        taken = {tuple(r) for r in con.execute("SELECT test_id, test_section FROM sections WHERE test_id IS NOT NULL AND state != 'ready'")}
        untaken = [t["id"] for t in con.execute("SELECT id, sections_json FROM tests WHERE exam_id = ? AND reserve = 1 ORDER BY created_at DESC, id DESC", (exam,))
                   if any((t["id"], s["id"]) not in taken for s in json.loads(t["sections_json"]))]
        days = (date.fromisoformat(test_date) - now.date()).days if test_date else None
        self.kept = keep_whole(untaken, days)
        self.due_edge = iso_utc(now - REDO_AFTER)
        self.timed_only: set[str] = set()       # families kept for a timed section (sets.bank_of fills it)
        self.fixed: set[str] = set()            # families whose miss is closed: nothing left to redo (sets.bank_of fills it)
        self.endless: set[str] = set()          # template families that can write new numbers on the spot (sets.bank_of fills it)

    # ---- the one rule ----
    def fits(self, q: Q, intent: str, kept: bool = True) -> bool:
        m = self.met.get(q.family)
        if q.family in self.held or kept and not m and q.test in self.kept:
            return False
        if intent in ("new", "first"):
            return m is None and q.family not in self.timed_only
        if intent == "test":                                         # new too, for a timed section
            return m is None
        if m is None:
            return False
        if intent == "variant":
            return q.id not in self.seen
        if intent == "redo":
            return m.ok is False and q.family not in self.fixed and m.answered <= self.due_edge and (q.id == m.last or q.family[0] != "t")
        return q.id in self.seen                                     # again

    def keep_for_timed(self, done: set[str], usable: set[str]) -> set[str]:
        """The families a drill leaves alone, a passage whole. `done`: topics that already have a right answer on the clock. `usable`: what a timed section could take."""
        ideas: dict[str, set[str]] = defaultdict(set)
        groups: dict[str, set[str]] = defaultdict(set)
        for q in self.questions:
            ideas[q.type].add(q.family)
            if q.family in usable and q.test not in self.kept:
                groups[q.passage or q.family].add(q.family)
        out: set[str] = set()
        rank = lambda g: (len(groups[g]), sha256(g.encode()).digest())  # noqa: E731
        for t in sorted(ideas):
            if t in done or len(ideas[t]) < KEEP_FROM:
                continue
            for g in sorted((g for g in groups if groups[g] & ideas[t]), key=rank):
                if len(out & ideas[t]) >= KEEP_TIMED:
                    break
                out |= groups[g]
        return out

    def pool(self, scope: str | None, intent: str, kept: bool = True) -> list[Q]:
        """One question a family, in id order. For a redo it is the very one that was missed."""
        out: dict[str, Q] = {}
        for q in self.questions:
            if in_scope(q, scope) and self.fits(q, intent, kept) and (q.family not in out or intent in ("redo", "again") and q.id == self.met[q.family].last):
                out[q.family] = q
        if intent == "variant" and self.endless:
            for q in self.questions:                    # every copy met: one with new numbers is written when the set is dealt
                if q.family in self.endless and q.family in self.met and q.family not in out and q.family not in self.held and in_scope(q, scope):
                    out[q.family] = replace(q, id=f"make:{q.id}")
        return list(out.values())

    def count(self, scope: str | None, intent: str = "new", kept: bool = True) -> int:
        return len(self.pool(scope, intent, kept))

    def waiting(self, scope: str) -> int:
        """New questions sitting in a set that is open."""
        return len({q.family for q in self.questions if q.family in self.held and q.family not in self.met and in_scope(q, scope)})

    def counts(self) -> dict[str, dict[str, int]]:
        """Every topic's numbers in one pass: scope -> {new, variant, redo, again}."""
        seen: dict[tuple[str, str], set[str]] = defaultdict(set)
        for q in self.questions:
            for intent in ("new", "variant", "redo", "again"):
                if self.fits(q, intent):
                    for scope in (q.section, q.type, f"{q.type}.{q.subtype}" if q.subtype else None):
                        if scope:
                            seen[scope, intent].add(q.family)
        for q in self.questions if self.endless else ():
            if q.family in self.endless and q.family in self.met and q.family not in self.held:
                for scope in (q.section, q.type, f"{q.type}.{q.subtype}" if q.subtype else None):
                    if scope:
                        seen[scope, "variant"].add(q.family)
        out: dict[str, dict[str, int]] = defaultdict(lambda: {"new": 0, "variant": 0, "redo": 0, "again": 0})
        for (scope, intent), fams in seen.items():
            out[scope][intent] = len(fams)
        return out

    # ---- choosing ----
    def choose(self, scope: str | None, intent: str, n: int, seed: str, stake: dict[str, float] | None = None, level: dict[str, float] | None = None,
               cap: int = 99, only: set[str] | None = None) -> list[Q]:
        """n of them, or all there are, a passage whole when it fits. New ones follow the test's own mix, tilted to what costs the most points and to the right difficulty."""
        pool, rnd = [q for q in self.pool(scope, intent) if only is None or q.id in only], random.Random(seed)
        if intent in ("redo", "again"):
            pool.sort(key=lambda q: (self.met[q.family].at, q.id))          # longest ago first
        else:
            per: dict[str, int] = defaultdict(int)
            for q in pool:
                per[q.type] += 1
            weight = {t["id"]: float((stake or {}).get(t["id"]) or t["test_weight"]) for t in self.pack.types}
            near = lambda q: (1.0, .55, .2, .06)[min(3, round(abs(q.difficulty - (level or {}).get(q.type, 2.0))))]  # noqa: E731
            pool.sort(key=lambda q: rnd.random() ** (per[q.type] / max(.01, weight.get(q.type, 1.0) * near(q))), reverse=True)     # weighted, without replacement
            begun = {q.passage for q in self.questions if q.passage and q.family in self.met}      # go on with a passage already begun before opening another: a timed section needs whole ones
            slots = iter(sorted((q for q in pool if q.passage), key=lambda q: q.passage not in begun))
            pool = [next(slots) if q.passage else q for q in pool]
        mates: dict[str, list[Q]] = defaultdict(list)
        for q in pool:
            mates[q.passage or q.id].append(q)
        got: list[list[Q]] = []
        used: set[str] = set()
        for whole in (True, False):                                         # whole passages first, then parts of one, so n is met when there are n
            for q in pool:
                room = n - len(used)
                group = sorted((m for m in mates[q.passage or q.id] if m.family not in used), key=lambda m: m.row)[:cap]
                if q.family in used or not room or whole and len(group) > room:
                    continue
                got.append(group[:room])
                used |= {m.family for m in group[:room]}
        if intent not in ("redo", "again"):
            got.sort(key=lambda g: sum(m.difficulty for m in g) / len(g))   # warm up first
        return [q for g in got for q in g]

    # ---- when it runs short ----
    def ladder(self, scope: str | None, intent: str, names: Any, can_make: bool = False) -> list[dict[str, Any]]:
        """What to offer next, best first, each with its count. Nothing here happens without a tap."""
        out: list[dict[str, Any]] = []

        def add(do: str, sc: str | None, n: int | None, label: str) -> None:
            if n is None or n > 0:
                out.append({"do": do, "scope": sc or "", "label": label, "n": n})

        def of(k: int) -> str:                                                  # one tap deals ten at most, so a longer list says so
            return f"10 of {k}" if k > 10 else str(k)

        here = names(scope) if scope else self.pack.name
        if intent not in ("new", "first"):
            add("new", scope, (k := self.count(scope)), f"{of(k)} new in {here}")
        up = scope.rpartition(".")[0] if scope else None
        while up:
            if (k := self.count(up)) and up != scope and names(up):
                add("new", up, k, f"{of(k)} new in {names(up)}")
                break
            up = up.rpartition(".")[0]
        if scope and not any(s["do"] == "new" for s in out) and (k := self.count(None)):
            add("new", None, k, f"{of(k)} new in {self.pack.name}")
        add("variant", scope, (k := self.count(scope, "variant") if intent != "variant" else 0), f"{of(k)} with new numbers")
        if intent != "redo":
            add("redo", scope, (k := self.count(scope, "redo")), f"Redo {of(k)} miss{'es' if k != 1 else ''}")
        add("open_test", scope, (k := self.count(scope, "new", kept=False) - self.count(scope)), f"{k} in a saved test")
        if can_make:
            add("make", scope, 5, "Make 5 new ones")
        if intent != "again":
            add("again", scope, (k := self.count(scope, "again")), f"Do {of(k)} again")
        if scope and not self.count(scope):                                     # done here: where more of the same is
            if not any(s["do"] == "open_test" for s in out):
                out.append({"do": "source", "scope": scope, "label": self.pack.official_step, "n": None})
            out.append({"do": "tutor", "scope": scope, "label": "Ask the tutor for 5", "n": None})
        if not out:                                                             # nothing here at all: anywhere in the test
            add("redo", None, (k := self.count(None, "redo")), f"Redo {of(k)} miss{'es' if k != 1 else ''}")
            add("open_test", None, (k := self.count(None, "new", kept=False) - self.count(None)), f"{k} in a saved test")
            add("again", None, (k := self.count(None, "again")), f"Do {of(k)} again")
        return out


def save_set(con: sqlite3.Connection, bank: Bank, qs: Iterable[Q], *, title: str, scope: str | None, intent: str, asked: int, request: str | None, timed: bool = False,
             by: str = "page", sid: str | None = None) -> str:
    """Write a dealt set. Call inside the transaction that built `bank`, so two taps cannot deal the same question twice."""
    sid, at = sid or "s" + secrets.token_hex(6), iso_utc(bank.now)
    con.execute("INSERT INTO sets(id, exam_id, title, scope, intent, timed, asked, request, by, opened_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (sid, bank.pack.id, title, scope, intent, int(timed), asked, request, by, at))
    con.executemany("INSERT INTO cards(set_id, pos, question_id, family) VALUES (?,?,?,?)", [(sid, k, q.id, q.family) for k, q in enumerate(qs)])
    return sid
