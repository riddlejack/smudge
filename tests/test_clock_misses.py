"""Missed on the clock, right without it: two made-up students with the same timed section, one who fixes every miss in blind review and one who fixes none."""
import json
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import plan, sets, study
from smudge.store import Store

T0 = datetime(2026, 12, 1, 16, tzinfo=timezone.utc)
FLAW = "lr.flaw"


def wrong(key):
    return next(c for c in "ABCDE" if c != key)


class Student:
    """Same sets, same answers. `fixes`: what blind review does with a miss."""

    def __init__(self, case, fixes, blank=False, twin=None):
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.fixes, self.blank, self.sid = fixes, blank, None
        if twin:                                    # the same record so far, question for question
            shutil.copytree(twin.store.data_dir, tmp.name, dirs_exist_ok=True)
        self.store = Store(Path(tmp.name))
        if twin:
            return
        self.store.load_packs()
        self.store.set_profile("lsat", test_date="2027-02-20")
        for d, t in enumerate(("lr.flaw", "lr.flaw", "lr.weaken", "lr.strengthen", "lr.principle")):       # a week of untimed work: Flaw mostly right
            self.drill(T0 + timedelta(days=d), t, misses=1 if t == FLAW else 2)

    def keys(self, rec, sid):
        return {r[0]: (r[1], r[2]) for r in rec.con.execute("SELECT c.pos, q.type, q.key_json FROM cards c JOIN questions q ON q.id = c.question_id WHERE c.set_id = ?", (sid,))}

    def drill(self, at, scope, misses, n=8):
        with sets.opened(self.store, at) as rec:
            s = sets.start(rec, intent="new", scope=scope, n=n, request=f"{scope}{at}")
            for pos, (_, key) in self.keys(rec, s["id"]).items():
                sets.answer(rec, s["id"], pos=pos, given=wrong(json.loads(key)) if pos < misses else json.loads(key), seconds=70, request=f"{at}{pos}")

    def timed(self, at, slip=FLAW, request="section"):
        """A timed Logical Reasoning section: every `slip` question missed, the rest right. Then blind review."""
        with sets.opened(self.store, at) as rec:
            sid = self.sid = sets.start_section(rec, section="lr", factor=1, request=request)["id"]
            sets.begin(rec, sid)
            keys = self.keys(rec, sid)
            for pos, (t, key) in keys.items():
                if t != slip or not self.blank:
                    sets.answer(rec, sid, pos=pos, given=wrong(json.loads(key)) if t == slip else json.loads(key), seconds=70)
            sets.finish(rec, sid, blind=True)
            for pos, (t, key) in keys.items():
                if t == slip:
                    right = json.loads(key)
                    sets.answer(rec, sid, pos=pos, given=right if self.fixes else next(c for c in "ABCDE" if c not in (right, wrong(right))))
            sets.finish(rec, sid, blind=False)
            return sum(t == slip for t, _ in keys.values())

    def at(self, when, what):
        with sets.opened(self.store, when) as rec:
            return what(rec)


AFTER = T0 + timedelta(days=6)


class TwoStudents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addCleanup = cls.addClassCleanup
        cls.fixed = Student(cls, True)
        cls.not_fixed = Student(cls, False, twin=cls.fixed)
        cls.n = [s.timed(AFTER) for s in (cls.fixed, cls.not_fixed)]

    def both(self, what, days=2):
        return [s.at(AFTER + timedelta(days=days, hours=1), what) for s in (self.fixed, self.not_fixed)]

    def flaw(self, days=2):
        return self.both(lambda rec: next(t for t in rec.progress()["topics"] if t["scope"] == FLAW), days)

    def test_the_plan_differs(self):
        a, b = self.both(plan.today)
        self.assertEqual((a["main"]["title"], a["main"]["section"]), ("Timed Logical Reasoning", {"section": "lr"}))
        self.assertEqual(a["why"], f"You missed {self.n[0]} on the clock in Logical Reasoning. Without it you got all of them right, so the clock is what to work on.")
        self.assertEqual(b["main"]["kind"], "set")
        a, b = ([i["text"] for i in next(w for w in p["weeks"] if w["now"])["items"]] for p in self.both(plan.plan, 0))
        self.assertIn("2 timed sections", a)
        self.assertIn("1 timed section", b)

    def test_it_does_not_lead_the_day_after_a_section(self):
        self.assertEqual([t["main"]["kind"] for t in self.both(plan.today, 1)], ["set", "set"])

    def test_the_topic_is_not_blamed_and_the_rate_still_tells_the_truth(self):
        a, b = self.flaw()
        self.assertEqual((a["clock_misses"], b["clock_misses"]), (self.n[0], 0))
        self.assertEqual((a["right"], a["answered"], a["misses_a_test"]), (b["right"], b["answered"], b["misses_a_test"]), "the test is on the clock, so they still cost points")
        a, b = self.both(lambda rec: rec.stakes[FLAW])
        self.assertLess(a, b)

    def test_review_sends_them_to_the_clock_not_to_a_redo(self):
        a, b = self.both(lambda rec: ([m["state"] for m in study.everything(rec)["misses"]], sets.bank_of(rec).count(FLAW, "redo")))
        self.assertEqual((a[0].count("clock"), b[0].count("clock")), (self.n[0], 0))
        self.assertEqual(b[1] - a[1], self.n[0])
        self.assertEqual(self.both(lambda rec: study.review(rec, "clock")["total"]), [self.n[0], 0]) if "total" in self.both(lambda rec: study.review(rec, "clock"))[0] else None

    def test_the_result_still_says_what_happened(self):
        for s, fixed in ((self.fixed, self.n[0]), (self.not_fixed, 0)):
            r = s.at(AFTER + timedelta(hours=1), lambda rec: sets.result(rec, s.sid))
            self.assertEqual((r["right"], r["timed"]["fixed"], r["timed"]["blind_right"]), (r["total"] - self.n[0], fixed, r["total"] - self.n[0] + fixed))


class Closing(unittest.TestCase):
    def test_only_the_clock_closes_one(self):
        s = Student(self, True)
        n = s.timed(AFTER)
        open_ = lambda d: s.at(AFTER + timedelta(days=d), lambda rec: sum(m["state"] == "clock" for m in rec.misses.values()))  # noqa: E731
        s.drill(AFTER + timedelta(days=1), FLAW, misses=0, n=5)
        self.assertEqual(open_(2), n, "right with no clock is what they could already do")
        with sets.opened(s.store, AFTER + timedelta(days=3)) as rec:
            self.assertIn("on the clock", next(t for t in rec.progress()["topics"] if t["scope"] == FLAW)["closes"])
        s.timed(AFTER + timedelta(days=4), slip=None, request="second")
        self.assertLess(open_(5), n)
        self.assertEqual(s.at(AFTER + timedelta(days=7), lambda rec: rec.short_of_time), ["lr"] if n >= 3 else [], "two sections are looked at, and one was read again")

    def test_a_run_of_them_needs_the_clock_on_two_later_days(self):
        s = Student(self, True)
        self.assertGreater(s.timed(AFTER), 1)
        state = lambda d: s.at(AFTER + timedelta(days=d), lambda rec: (rec.cells[FLAW]["state"], rec.cells[FLAW]["closes"]))  # noqa: E731
        s.drill(AFTER + timedelta(days=1), FLAW, misses=0, n=8)
        s.timed(AFTER + timedelta(days=2), slip=None, request="second")
        self.assertNotEqual(state(2)[0], "secure", "one good section after a bad one could be luck")
        self.assertIn("on the clock", state(2)[1])
        s.timed(AFTER + timedelta(days=4), slip=None, request="third")
        self.assertNotIn("on the clock", state(4)[1] or "")

    def test_left_blank_counts_as_time_too(self):
        s = Student(self, True, blank=True)
        n = s.timed(AFTER)
        self.assertEqual(s.at(AFTER + timedelta(days=2), lambda rec: (rec.on_clock["lr"]["missed"], rec.on_clock["lr"]["knew"], rec.short_of_time)), (n, n, ["lr"]))

    def test_a_guess_in_blind_review_is_not_knowing_it(self):
        s = Student(self, True)
        s.timed(AFTER)
        with s.store.transaction() as con:
            con.execute("UPDATE answers SET confidence = 'guess' WHERE mode = 'blind'")
        self.assertEqual(s.at(AFTER + timedelta(days=2), lambda rec: (sum(r["clock_miss"] for r in rec.rows), rec.short_of_time)), (0, []))

    def test_a_record_with_no_blind_review_reads_as_before(self):
        s = Student(self, True)
        other = Student(self, False, twin=s)
        s.timed(AFTER)
        with s.store.transaction() as con:
            con.execute("UPDATE cards SET blind_answer_id = NULL")
            con.execute("DELETE FROM answers WHERE mode = 'blind'")
        other.timed(AFTER)
        what = lambda rec: (plan.today(rec)["main"], plan.plan(rec)["weeks"], {t: (c["state"], c["stake"], c["closes"], c["misses_per_test"]) for t, c in rec.cells.items()}, sorted(m["state"] for m in rec.misses.values()))  # noqa: E731
        when = AFTER + timedelta(days=2)
        self.assertEqual(s.at(when, what), other.at(when, what))


if __name__ == "__main__":
    unittest.main()
