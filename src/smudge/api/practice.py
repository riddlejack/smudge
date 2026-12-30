"""Topics with how many new questions each has, whole tests, and making more. Owner: core."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from smudge import beneath, make, sets, ways_run
from smudge.api.http import Request, Routes

routes = Routes()


def topics_of(rec: Any) -> Any:
    """scope -> one topic's numbers, its ways to study and its sub-topics. Reads the bank once."""
    bank = sets.bank_of(rec)
    counts, tally, offers = bank.counts(), rec.tally, ways_run.offers(rec)
    known = {r[0] for r in rec.con.execute("SELECT id FROM families WHERE exam_id = ?", (rec.pack.id,))}
    subs = {t["id"]: [f"{t['id']}.{u['id']}" for u in t.get("subtypes") or []] for t in rec.pack.types}

    def topic(scope: str) -> dict[str, Any]:
        right, answered = tally.get(scope, (0, 0))
        return {"scope": scope, "name": ways_run.title_of(rec, scope), "section": rec.names.section[scope], **counts[scope], "open": bank.waiting(scope) if bank.held else 0, "right": right, "answered": answered,
                "make": sets.offer(rec, scope, known), "ways": offers(scope), "children": [topic(s) for s in subs.get(scope, [])]}
    return topic


def groups_of(exam: str) -> dict[str, Any]:
    """How a long list of topics or kinds is split up on the page, from the exam's own groups.json. An exam without one shows a plain list."""
    f = Path(__file__).parents[1] / "data" / "exams" / exam / "groups.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


@routes.get("/api/practice")
def practice(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        topic = topics_of(rec)
        costs = sorted(((c["misses_per_test"], t) for t, c in rec.cells.items() if c["need"] == 0 and (c["misses_per_test"] or 0) >= .5), reverse=True)[:3]
        return {"sections": [{"id": s["id"], "name": s["name"], "topics": [topic(t["id"]) for t in rec.pack.types if t["section"] == s["id"]]} for s in rec.pack.sections],
                "groups": groups_of(rec.pack.id), "open": sets.open_sets(rec), "cards": ways_run.tally_cards(ways_run.cards_of(rec, None)),
                "learn": ways_run.learn(rec), "under": beneath.offer(rec, sets.bank_of(rec)), "unplaced": [s["id"] for s in rec.pack.sections if s["id"] not in rec.start_at and sets.bank_of(rec).count(s["id"]) >= 10], "sims": sets.next_simulation(rec, sets.bank_of(rec)), "costs": [{"scope": t, "name": rec.names(t), "misses": m} for m, t in costs]}


@routes.get("/api/tests")
def tests(req: Request) -> dict[str, Any]:
    with sets.opened(req.store) as rec:
        out = [ways_run.test_out(rec, t) for t in rec.con.execute("SELECT * FROM tests WHERE exam_id = ? ORDER BY created_at, id", (rec.pack.id,)).fetchall()]
    return {"tests": out}


@routes.post("/api/practice/make")
def make_more(req: Request) -> dict[str, Any]:
    scope, request = req.need("scope", "request")
    return {"job": make.start(req.store, scope, int(req.json().get("n") or 5), str(request))}
