"""A made-up student for any exam, so someone with no record can see what the app does with one. Nobody real is behind it.

Eight weeks of answers up to today. It answers questions from the bank where there are enough, and logs the rest as results from a prep site.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from smudge import fsrs
from smudge.contract import iso_utc
from smudge.exams import ExamPack, load_exam
from smudge.store import Store

SITE = "Sample prep site"
GOALS = {"lsat": "165", "gre": "314", "gmat": "655", "sat": "1400", "act": "30"}
SCORES = {"lsat": (154, 159), "gre": (299, 306), "gmat": (565, 615), "sat": (1180, 1270), "act": (24, 27)}


def _wrong(rnd: random.Random, kind: str, choices: list[dict[str, Any]], key: Any) -> Any:
    ids = [c["id"] for c in choices]
    if kind == "one":
        return rnd.choice([i for i in ids if i != key] or [key])
    if kind == "many":
        return sorted(key[:-1] + [rnd.choice([i for i in ids if i not in key] or key[:1])])
    if kind == "number":
        return "1" if key["value"] != "1" else "2"
    return {k: (v if n else next((i for i in ("A", "B", "C") if i != v), v)) for n, (k, v) in enumerate(key.items())}


def seed_demo_store(store: Store, exam_id: str = "lsat", reference_now: datetime | None = None) -> None:
    """Fill an empty store. The same day gives the same student."""
    pack, now = load_exam(exam_id), reference_now or datetime.now(timezone.utc)
    rnd = random.Random(f"{exam_id}:{now.date()}")
    store.load_packs()
    test_day = (now + timedelta(days=47)).date().isoformat()
    store.set_profile(pack.id, display_name="Sam", target_score=GOALS.get(pack.id), test_date=test_day, hours_per_week=8, tz_name="America/New_York", is_sample=True)
    with store.transaction() as con:
        con.execute("UPDATE profile SET stage = 'own', site = ?, onboarded_at = ?", (SITE, iso_utc(now - timedelta(days=57))))
        _answers(con, pack, rnd, now)
        _studied(con, pack, random.Random(f"ways:{exam_id}:{now.date()}"), now)
        took = SCORES.get(pack.id, ())                    # an exam without a score scale has no made-up scores
        for k, (days, total) in enumerate(zip((44, 12), took)):
            con.execute("INSERT INTO scores VALUES (?,?,?,?,?,'{}',?)", (f"k{k}", pack.id, (now - timedelta(days=days)).date().isoformat(), f"Official practice test {k + 1}", total, iso_utc(now)))
        con.execute("INSERT INTO notes(id, kind, text, by, created_at) VALUES ('n1', 'learned', 'Rushes the last five questions of a timed section, then misses easy ones.', 'tutor', ?)", (iso_utc(now - timedelta(days=4)),))
        for k, w in enumerate(con.execute("SELECT id FROM words WHERE exam_id = ? ORDER BY rank, word LIMIT 60", (pack.id,)).fetchall()):
            st = None
            for back in sorted(rnd.sample(range(1, 30), rnd.randint(1, 5)), reverse=True):
                st = fsrs.review(st, "again" if rnd.random() < .12 else "good", now - timedelta(days=back))
            con.execute("UPDATE words SET fsrs_json = ?, stage = ?, days = ?, due_at = ?, last_at = ? WHERE id = ?",
                        (json.dumps(st), 2 if fsrs.status(st) == "known" else 1, fsrs.interval(st["s"]), st["due"], st["last"], w[0]))


def _studied(con: Any, pack: ExamPack, rnd: random.Random, now: datetime) -> None:
    """Some cards learned and a few quick rounds, getting faster."""
    from smudge import ways
    d = ways.pack_of(pack.id)
    for c in d["cards"][::3]:
        st = None
        for back in sorted(rnd.sample(range(1, 24), rnd.randint(1, 4)), reverse=True):
            g, at = "again" if rnd.random() < .15 else "good", now - timedelta(days=back)
            st = fsrs.review(st, g, at)
            con.execute("INSERT INTO study_tries(exam_id, kind, item, scope, given, correct, ms, at) VALUES (?,'card',?,?,?,?,?,?)", (pack.id, c["id"], c["scope"], g, int(g != "again"), rnd.randint(2500, 9000), iso_utc(at)))
        if st:
            con.execute("INSERT INTO study_cards(card_id, exam_id, stage, fsrs_json, due_at, last_at) VALUES (?,?,?,?,?,?)", (c["id"], pack.id, 2 if fsrs.status(st) == "known" else 1, json.dumps(st), st["due"], st["last"]))
    for s in d["spots"][:4]:
        for k, back in enumerate((16, 9, 3)):
            for i in rnd.sample(s["items"], min(12, len(s["items"]))):
                ok = rnd.random() < .6 + .12 * k
                con.execute("INSERT INTO study_tries(exam_id, kind, item, scope, round, given, correct, ms, at) VALUES (?,'spot',?,?,?,?,?,?,?)",
                            (pack.id, i["id"], s["scope"], f"demo-{s['scope']}-{k}", i["answer"] if ok else "", int(ok), rnd.randint(3000, 9000) - 1200 * k, iso_utc(now - timedelta(days=back))))


def _answers(con: Any, pack: ExamPack, rnd: random.Random, now: datetime) -> None:
    supply: dict[str, list[Any]] = defaultdict(list)
    for q in con.execute("SELECT * FROM questions WHERE exam_id = ? AND playable = 1 AND retired_at IS NULL ORDER BY id", (pack.id,)):
        supply[q["type"]].append(q)
    for t, qs in supply.items():
        rnd.shuffle(qs)
        supply[t] = qs[: len(qs) // 2]                                      # leave half new
    types = [t for t in pack.types if not pack.section_by_id[t["section"]].get("optional")]
    weak = {t["id"] for t in sorted(types, key=lambda t: -t["test_weight"])[1:3]}
    n = 0
    used: set[str] = set()

    def one(t: dict[str, Any], at: datetime, session: str, timed: bool, week: int, test: str | None, span: tuple[datetime, datetime]) -> None:
        nonlocal n
        n += 1
        level = rnd.choice((1, 2, 2, 3, 3, 4))
        budget, q = pack.section_budget_seconds(t["section"]), None
        while supply[t["id"]] and not q:
            q = supply[t["id"]].pop()
            q = None if q["family"] in used else q
        right = rnd.random() < (.42 if t["id"] in weak else .90) + .01 * week - .05 * (level - 2)
        if q:
            qid, fam, key, kind = q["id"], q["family"], json.loads(q["key_json"]), json.loads(q["response_json"])["kind"]
            given = (key["value"] if kind == "number" else key) if right else _wrong(rnd, kind, json.loads(q["choices_json"]), key)
        else:
            qid = f"sample-{pack.id}-{n}"
            fam, given = f"i:{qid}", None
            con.execute("INSERT INTO families(id, exam_id, kind) VALUES (?, ?, 'item')", (fam, pack.id))
            con.execute("INSERT INTO questions(id, exam_id, section, type, difficulty, origin, source_json, family, hash, playable, created_at) VALUES (?,?,?,?,?,'logged',?,?,?,0,?)",
                        (qid, pack.id, t["section"], t["id"], level, json.dumps({"name": SITE, "ref": str(n)}), fam, fam, iso_utc(at)))
        used.add(fam)
        aid, secs = f"sample-a{n}", max(12, round(rnd.gauss(budget * (1.15 if t["id"] in weak else .9), budget * .3)))
        con.execute("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, given_json, correct, seconds, clock, mode, source, platform_test_id, session_started_at, session_ended_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (aid, qid, fam, pack.id, session, iso_utc(at), None if given is None else json.dumps(given), int(right), secs, "section" if timed else "untimed",
                                                                ("full_test" if test else "section") if timed else "drill", "app" if q else SITE, test, iso_utc(span[0]), iso_utc(span[1])))
        con.execute("INSERT INTO exposures(family, question_id, passage_id, at, kind, correct) VALUES (?,?,?,?,?,?)", (fam, qid, q["passage_id"] if q else None, iso_utc(at), "answered" if q else "external", int(right)))
        if not right and rnd.random() < .7:
            causes = [c for c in pack.causes if t["section"] in c["sections"]]
            c = causes[0] if rnd.random() < .45 else rnd.choice(causes)
            con.execute("INSERT INTO reviews(answer_id, cause, stage, by, created_at) VALUES (?, ?, ?, 'you', ?)", (aid, c["id"], c["stage"], iso_utc(at)))

    def sitting(at: datetime, pick: list[dict[str, Any]], session: str, timed: bool, week: int, test: str | None = None) -> datetime:
        step = [pack.section_budget_seconds(t["section"]) * rnd.uniform(.7, 1.2) for t in pick]
        end, t0 = at + timedelta(seconds=sum(step)), at
        for t, s in zip(pick, step):
            at += timedelta(seconds=s)
            one(t, at, session, timed, week, test, (t0, end))
        return end

    mix = lambda sid, k: rnd.choices([t for t in types if t["section"] == sid], [t["test_weight"] for t in types if t["section"] == sid], k=k)  # noqa: E731
    secs = [s for s in pack.sections if not s.get("optional")]
    for back in range(56, 0, -1):
        day, week = (now - timedelta(days=back)).replace(hour=22, minute=rnd.choice((5, 20, 40)), second=0, microsecond=0), (56 - back) // 7
        if back % 7 == 3:                                                   # the day for old misses: about half of those that have rested get redone
            rest = con.execute("SELECT a.question_id, a.family, a.seconds, q.key_json, q.choices_json FROM answers a JOIN questions q ON q.id = a.question_id WHERE a.exam_id = ? AND q.playable = 1 AND a.answered_at < ?"
                               " GROUP BY a.family HAVING max(a.answered_at) AND a.correct = 0 ORDER BY a.family", (pack.id, iso_utc(day - timedelta(days=2)))).fetchall()
            for k, m in enumerate(r for r in rest if rnd.random() < .5):
                at, right, key = day + timedelta(minutes=2 * k), rnd.random() < .8, json.loads(m["key_json"])
                key = key["value"] if isinstance(key, dict) and "value" in key else key
                con.execute("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, given_json, correct, seconds, clock, mode, first_sight, source) VALUES (?,?,?,?,?,?,?,?,?,'untimed','drill',0,'app')",
                            (f"sample-r{back}-{k}", m["question_id"], m["family"], pack.id, f"r{back}", iso_utc(at), json.dumps(key if right or not isinstance(key, str) else next((c["id"] for c in json.loads(m["choices_json"])[::-1] if c["id"] != key), "1" if key != "1" else "2")), int(right), m["seconds"]))
                con.execute("INSERT INTO exposures(family, question_id, at, kind, correct) VALUES (?,?,?,'answered',?)", (m["family"], m["question_id"], iso_utc(at), int(right)))
            continue
        if back % 7 == 0:                                                   # a timed section a week. Two of them are one "full test" split over two days
            s = secs[week % len(secs)]
            sitting(day, mix(s["id"], min(20, s["blocks"][0]["questions"])), f"d{back}", True, week, "sample-test" if week in (3, 4) else None)
        else:
            focus = rnd.choices(types, [t["test_weight"] for t in types])[0]
            sitting(day, [focus] * rnd.randint(5, 9), f"d{back}", False, week)


def sample_store(own: Store, exam_id: str) -> Store:
    """The made-up student's own folder, kept apart from the person's records. Made fresh when it is a day old or the questions have changed since."""
    folder = own.data_dir / "sample"
    with own.connect() as con:
        packs = hashlib.sha256(repr([tuple(r) for r in con.execute("SELECT id, hash FROM packs ORDER BY id")]).encode()).hexdigest()[:8]
    path = folder / f"{exam_id}-{date.today().isoformat()}-{packs}.db"
    if not path.exists():
        for old in folder.glob(f"{exam_id}-*.db*") if folder.is_dir() else []:
            old.unlink(missing_ok=True)
        try:
            seed_demo_store(Store(folder, db_name=path.name), exam_id)
        except BaseException:
            for f in folder.glob(path.name + "*"):
                Path(f).unlink(missing_ok=True)
            raise
    return Store(folder, db_name=path.name)
