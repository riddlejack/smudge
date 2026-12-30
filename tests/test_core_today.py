"""Today leads with what costs most, even when that topic has hardly any new questions left."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from smudge import plan, sets, ways_run
from smudge.deal import Bank
from smudge.store import Store

NOW = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)
DEAR, CHEAP = "quant.algebra", "quant.word_problems"


class Leads(unittest.TestCase):
    def today(self, *, left: int, ago: int, today_too: int = 0, lesson: bool = False, numbers: bool = False, due: int | None = None):
        """Every topic answered well but DEAR, which has `left` new questions and whose misses are `ago` days old. `today_too`: this many of its answers were today.
        `lesson`: its lesson was begun before. `numbers`: its templates can write new numbers. `due`: this many redos are due in all."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(Path(tmp.name))
        store.set_profile("gre", tz_name="UTC")
        store.load_packs()
        with sets.opened(store, NOW) as rec:
            for t in rec.pack.types:
                got = rec.con.execute("SELECT id, family FROM questions WHERE type = ? AND playable = 1 GROUP BY family ORDER BY id", (t["id"],)).fetchall()
                for k, q in enumerate(got[:len(got) - left] if t["id"] == DEAR else got[:12]):
                    right = t["id"] != DEAR or k % 3 == 0
                    at = (NOW - (timedelta(hours=1) if today_too and t["id"] == DEAR and k < today_too else timedelta(days=ago, minutes=k))).isoformat()
                    rec.con.execute("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, correct, seconds, clock, mode, source) VALUES (?,?,?,'gre','s',?,?,60,'untimed','drill','app')", (q["id"], q["id"], q["family"], at, int(right)))
                    rec.con.execute("INSERT INTO exposures(family, question_id, at, kind, correct) VALUES (?,?,?,'answered',?)", (q["family"], q["id"], at, int(right)))
            if lesson:
                rec.con.execute("INSERT INTO sets(id, exam_id, title, scope, intent, way, asked, opened_at, closed_at) VALUES ('l', 'gre', 'Lesson', ?, 'pick', 'lesson', 6, ?, ?)", (DEAR, NOW.isoformat(), NOW.isoformat()))
            # ideas she has met that have another copy with other numbers
            self.renewable = rec.con.execute("SELECT count(*) FROM (SELECT family FROM questions WHERE exam_id = 'gre' AND type = ? AND playable = 1 GROUP BY family HAVING count(*) > 1 AND family IN (SELECT family FROM exposures))", (DEAR,)).fetchone()[0]
            count = Bank.count
            with patch.object(Bank, "count", lambda bank, scope, intent="new", kept=True: due if due and (scope, intent) == (None, "redo") else 0 if intent == "variant" and not numbers else count(bank, scope, intent, kept)):
                return plan.today(type(rec).of(store, rec.con, NOW))

    def test_a_dear_topic_short_of_new_ones_leads_with_its_redos(self):
        t = self.today(left=2, ago=5)
        self.assertEqual((t["main"]["start"]["intent"], t["main"]["start"]["scope"]), ("redo", DEAR))
        self.assertIn("costs you the most", t["why"])
        self.assertEqual(t["more"][0]["start"]["intent"], "new")                    # the cheap set is still offered, second

    def test_with_nothing_due_it_leads_to_the_lesson_once(self):
        self.assertEqual(self.today(left=2, ago=1)["main"]["to"], f"/practice/{DEAR}")
        self.assertNotIn(DEAR, str(self.today(left=2, ago=1, lesson=True)["main"]))            # begun before: it does not sit there for days

    def test_new_numbers_come_before_the_lesson(self):
        start = self.today(left=2, ago=1, numbers=True)["main"]["start"]
        self.assertGreater(self.renewable, 4)
        self.assertEqual(start, {"intent": "variant", "scope": DEAR, "n": min(10, self.renewable)})

    def test_the_general_redo_stays_when_its_count_is_the_size_of_the_new_set(self):
        n = self.today(left=30, ago=5)["main"]["start"]["n"]                       # how big the new set is depends on the bank
        t = self.today(left=30, ago=5, due=n)
        self.assertEqual((t["main"]["start"]["intent"], t["main"]["start"]["n"]), ("new", n))
        self.assertIn(n, [x["start"]["n"] for x in t["more"] if x["id"] == "redo"])

    def test_new_questions_come_first_when_there_are_enough(self):
        self.assertEqual(self.today(left=30, ago=5)["main"]["start"], {"intent": "new", "scope": DEAR, "n": self.today(left=30, ago=5)["main"]["start"]["n"]})

    def test_once_worked_on_today_it_gives_way(self):
        self.assertNotIn(DEAR, str(self.today(left=2, ago=5, today_too=5)["main"]))
        self.assertNotIn(DEAR, str(self.today(left=2, ago=1, today_too=6)["main"]))

    def test_one_answer_today_does_not_take_its_turn(self):
        self.assertEqual(self.today(left=2, ago=5, today_too=1)["main"]["start"]["scope"], DEAR)
        self.assertEqual(self.today(left=30, ago=5, today_too=1)["main"]["start"]["scope"], DEAR)


class Beginner(unittest.TestCase):
    """Whoever is just starting meets the topics the rest is built on first, in the plan as on the page that says where to begin."""
    def weeks(self, stage: str, answered: int = 0, ago: int = 0):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(Path(tmp.name))
        store.set_profile("lsat", tz_name="UTC")
        store.load_packs()
        with store.connect() as con:
            con.execute("UPDATE profile SET stage = ?", (stage,))
        with sets.opened(store, NOW) as rec:
            first = rec.pack.start[0]
            for k, q in enumerate(rec.con.execute("SELECT id, family FROM questions WHERE type = ? AND playable = 1 GROUP BY family ORDER BY id LIMIT ?", (first, answered)).fetchall()):
                rec.con.execute("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, correct, seconds, clock, mode, source) VALUES (?,?,?,'lsat','s',?,1,60,'untimed','drill','app')",
                                (f"a{k}", q["id"], q["family"], (NOW - timedelta(days=ago, minutes=k)).isoformat()))
            rec = type(rec).of(store, rec.con, NOW)
            return rec.pack.start, [[i["scope"] for i in w["items"] if i.get("scope")] for w in plan.plan(rec)["weeks"]], plan.plan(rec)["weeks"][0]["title"]

    def test_the_plan_starts_where_the_page_says_to_begin(self):
        start, weeks, title = self.weeks("starting")
        self.assertEqual(weeks[0], start[:len(weeks[0])])
        self.assertEqual(title, "Start with the basics")
        self.assertIn(start[len(weeks[0])], weeks[1] + weeks[2])                     # and goes on through them
        self.assertEqual(self.weeks("starting", answered=3)[1][0], weeks[0])         # the first answers do not change the week

    def test_a_topic_with_a_rate_leaves_the_front(self):
        start, weeks, _ = self.weeks("starting", answered=12, ago=4)
        self.assertNotIn(start[0], next(w for w in weeks if start[1] in w)[:1])

    def test_nobody_else_is_sent_back_to_the_basics(self):
        start, weeks, title = self.weeks("own")
        self.assertNotEqual(weeks[0], start[:len(weeks[0])])
        self.assertEqual(title, "See where you stand")


class Weeks(unittest.TestCase):
    """The plan asks only for what there is: the makers' own timed sections as many times as they offer them, and near the end."""
    def store(self, exam: str, stage: str, date: str | None) -> Store:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(Path(tmp.name))
        store.set_profile(exam, tz_name="UTC", test_date=date)
        store.load_packs()
        with store.connect() as con:
            con.execute("UPDATE profile SET stage = ?", (stage,))
        return store

    def plan(self, exam: str, stage: str, date: str | None):
        store = self.store(exam, stage, date)
        with sets.opened(store, NOW) as rec:
            return rec.pack, [[i["text"] for i in w["items"]] for w in plan.plan(rec)["weeks"]], [w["title"] for w in plan.plan(rec)["weeks"]]

    def test_one_official_test_is_named_once_and_late(self):
        pack, weeks, titles = self.plan("sie", "own", "2027-03-30")
        self.assertEqual(sum(x.get("sections", 0) for x in pack.card()["links"]), 1)
        at = [k for k, w in enumerate(weeks) if any("from an official test" in t for t in w)]
        self.assertEqual(at, [len(weeks) - 2])                                      # the week before the test
        for w, title in zip(weeks, titles):
            self.assertEqual(title == "Timed sections", any("timed section" in t for t in w) and title != "Test week", w)

    def test_a_full_test_of_ours_is_planned_where_the_makers_give_none(self):
        """CFA Level I has no free official test: the plan leads to one of ours three weeks out, and no week is only cards."""
        with sets.opened(self.store("cfa-1", "own", None), NOW) as rec:
            stock = sets.bank_of(rec).count(None, "test")
        for stage, date in (("starting", "2027-02-23"), ("own", "2027-02-23"), ("starting", "2027-05-18"), ("own", "2027-05-18")):
            _, weeks, titles = self.plan("cfa-1", stage, date)
            self.assertEqual([k for k, w in enumerate(weeks) if any(t.startswith("One full test, 180 questions in 4 hours 30 min") for t in w)], [len(weeks) - 4], (stage, date))
            self.assertTrue(any(t.startswith("Build your full test now") for t in weeks[0]))
            for w in weeks[:-1]:
                self.assertTrue(any(" new" in t or "full test" in t for t in w), (stage, date, w))
            new = sum(int(n) for w in weeks for t in w for n in re.findall(r"(\d+) new", t))
            self.assertGreaterEqual(stock - 180, new)                          # the plan never promises a question twice
        self.assertFalse([t for w in self.plan("cfa-1", "own", None)[1] for t in w if "full test" in t])
        for other in ("sie", "gmat", "lsat"):
            self.assertNotIn("full test", str(self.plan(other, "own", "2027-03-30")[1]), other)

    def test_every_topic_is_met_before_the_full_test_however_close_the_date(self):
        for date in ("2027-01-10", "2027-01-17", "2027-01-24", "2027-01-31", "2027-02-23"):                      # two weeks out to nine
            for stage in ("starting", "own"):
                pack, weeks, _ = self.plan("cfa-1", stage, date)
                at = next((k for k, w in enumerate(weeks) if any(t.startswith("One full test") for t in w)), len(weeks) - 1)
                said = " ".join(t for w in weeks[:at] for t in w)
                self.assertFalse([t["name"] for t in pack.types if t["name"] not in said], (date, stage))
                self.assertEqual(at == len(weeks) - 1, date == "2027-01-10")            # with two weeks left there is no time for one
                self.assertIn("Read the ethics cards again", weeks[-1])

    def test_the_full_test_moves_on_once_it_is_built_and_taken(self):
        store = self.store("cfa-1", "own", "2027-01-19")                            # four weeks out, so it is due next week
        with sets.opened(store, NOW) as rec:
            ways_run.build_test(rec, "one")
            tid, parts = rec.con.execute("SELECT id, sections_json FROM tests WHERE id LIKE 'own-%'").fetchone()
            weeks = plan.plan(type(rec).of(store, rec.con, NOW))["weeks"]
            self.assertNotIn("Build your full test", str(weeks))
            self.assertEqual([w["title"] for w in weeks].count("Full test"), 1)
            for k, p in enumerate(json.loads(parts)):
                rec.con.execute("INSERT INTO sets(id, exam_id, title, intent, asked, opened_at) VALUES (?, 'cfa-1', 'x', 'new', 90, ?)", (f"s{k}", NOW.isoformat()))
                rec.con.execute("INSERT INTO sections(id, set_id, section, name, seconds, test_id, test_section, state, started_at) VALUES (?, ?, ?, 'x', 8100, ?, ?, 'done', ?)", (f"x{k}", f"s{k}", p["section"], tid, p["id"], NOW.isoformat()))
            now = plan.plan(type(rec).of(store, rec.con, NOW))["weeks"][0]
            self.assertIn(True, [i["done"] for i in now["items"] if i["text"].startswith("One full test")])
            later = plan.plan(type(rec).of(store, rec.con, NOW + timedelta(days=7)))["weeks"]
            self.assertNotIn("One full test", str(later))

    def test_the_first_answers_do_not_change_the_week_before_a_full_test(self):
        store = self.store("cfa-1", "starting", "2027-02-23")
        with sets.opened(store, NOW) as rec:
            topics = lambda r: [i["scope"] for i in plan.plan(r)["weeks"][0]["items"] if i.get("scope")]  # noqa: E731
            before = topics(rec)
            q = rec.con.execute("SELECT id, family FROM questions WHERE type = ? AND playable = 1 LIMIT 1", (before[0],)).fetchone()
            rec.con.execute("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, correct, seconds, clock, mode, source) VALUES ('a', ?, ?, 'cfa-1', 's', ?, 1, 60, 'untimed', 'drill', 'app')", (q["id"], q["family"], NOW.isoformat()))
            self.assertEqual(topics(type(rec).of(store, rec.con, NOW)), before)

    def test_a_beginner_is_taught_a_topic_once_before_it_is_drilled(self):
        _, weeks, _ = self.plan("lsat", "starting", "2027-03-30")
        said = [t for w in weeks for t in w if t.startswith("Main Conclusion")]
        self.assertRegex(said[0], r"^Main Conclusion, a lesson and \d+ new$")
        self.assertFalse([t for t in said[1:] if "lesson" in t])
        self.assertNotIn("lesson", str(self.plan("lsat", "own", "2027-03-30")[1]))

    def test_an_exam_of_facts_has_cards_every_week(self):
        self.assertTrue(all("100 cards" in w for w in self.plan("sie", "own", None)[1]))
        self.assertNotIn("cards", str(self.plan("lsat", "own", None)[1]))


if __name__ == "__main__":
    unittest.main()
