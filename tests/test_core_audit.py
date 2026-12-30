"""Every bug in the December audit, each with the test that failed before it was fixed."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import importer, sets
from smudge.contract import validate_attempt
from smudge.exams import list_exams, load_exam
from smudge.mastery import build_mastery_ledger
from smudge.record import project
from smudge.store import Store

NOW = datetime(2026, 12, 20, 18, tzinfo=timezone.utc)


def ans(i, at, ok=True, qtype="lr.weaken", section="lr", **kw):
    return {"id": f"a{i}", "question_id": f"q{i}", "section": section, "qtype": qtype, "difficulty": 4, "session_id": f"s{at:%m%d}", "answered_at": at.isoformat(),
            "correct": ok, "given": "A", "seconds": 60, "clock": "section", "mode": "section", "aided": False, "confidence": "sure", "p_takers": None} | kw


class Audit(unittest.TestCase):
    def setUp(self):
        self.lsat = load_exam("lsat")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name))
        self.store.set_profile("lsat", tz_name="America/Chicago")

    def test_1_the_word_false_is_false(self):
        raw = {"id": "a", "question_id": "q", "session_id": "s", "answered_at": "2026-12-01T10:00:00Z", "correct": "false"}
        for word, want in (("false", False), ("FALSE", False), ("no", False), ("0", False), ("", False), (None, False), ("true", True), ("1", True), (True, True)):
            self.assertIs(validate_attempt(raw | {"aided": word}, self.lsat).aided, want, word)
        with sets.opened(self.store) as rec:
            d = importer.draft(rec, "x.csv", "question_id,section,qtype,answered_at,correct,aided\nq1,lr,lr.flaw,2026-12-01T10:00:00Z,false,false\n")
            self.assertEqual(importer.commit(rec, d["id"], None, keep=True)["added"], 1)
        with sets.opened(self.store) as rec:
            self.assertEqual([(r["correct"], bool(r["aided"])) for r in rec.rows], [(False, False)])
            self.assertEqual(rec.progress()["answered"], 1)

    def test_2_no_answers_no_weakness(self):
        with sets.opened(self.store) as rec:
            p = rec.progress()
        self.assertIsNone(p["misses_a_test"])
        self.assertTrue(all(t["misses_a_test"] is None and t["state"] == "new" for t in p["topics"]))

    def test_3_one_miss_projects_nothing(self):
        cells = build_mastery_ledger([ans(1, NOW, False)], self.lsat, now=NOW)["types"]
        self.assertIsNone(project(cells, self.lsat)[0])
        self.assertTrue(all(c["need"] for c in cells))

    def test_4_mastery_expires_on_the_real_clock(self):
        start = datetime.now(timezone.utc) - timedelta(days=80)
        rows = [ans(100 + d, start + timedelta(days=d), qtype="lr.flaw") for d in range(6)] + [ans(d, start + timedelta(days=d, minutes=5)) for d in range(6)]
        state = lambda **kw: next(t["state"] for t in build_mastery_ledger(rows, self.lsat, **kw)["types"] if t["type_id"] == "lr.weaken")  # noqa: E731
        self.assertEqual(state(now=start + timedelta(days=6)), "secure")
        self.assertEqual(state(now=start + timedelta(days=16)), "due")
        self.assertEqual(state(), "never")

    def test_14_every_requirement_is_listed(self):
        rows = [ans(i, NOW - timedelta(days=9 - i), ok=i % 2 != 0) for i in range(9)]
        cell = next(t for t in build_mastery_ledger(rows, self.lsat, now=NOW)["types"] if t["type_id"] == "lr.weaken")
        self.assertEqual(cell["state"], "shaky")
        self.assertGreater(len(cell["missing"]), 1)

    def test_15_an_estimate_sits_inside_its_own_range(self):
        for right in range(0, 13):
            rows = [ans(i, NOW - timedelta(days=1, minutes=i), ok=i < right) for i in range(12)]
            cell = next(t for t in build_mastery_ledger(rows, self.lsat, now=NOW)["types"] if t["type_id"] == "lr.weaken")
            lo, hi = cell["misses_per_test_range"]
            self.assertTrue(lo <= cell["misses_per_test"] <= hi, (right, cell["misses_per_test"], lo, hi))

    def test_16_a_projection_follows_the_tests_mix_not_yours(self):
        rows = [ans(i, NOW - timedelta(minutes=i), ok=i % 10 != 0) for i in range(200)]                                                    # LR: 10% missed, lots of it
        rows += [ans(300 + i, NOW - timedelta(minutes=300 + i), ok=i % 2 == 0, qtype="rc.inference", section="rc") for i in range(20)]     # RC: half missed, little of it
        got = project(build_mastery_ledger(rows, self.lsat, now=NOW)["types"], self.lsat)[0]["mid"]
        self.assertAlmostEqual(got, 50 * .1 + 27 * .5, delta=1.5)

    def test_17_an_unknown_zone_is_refused_not_utc(self):
        from smudge.contract import ContractError
        with self.assertRaises(ContractError):
            self.store.set_profile("lsat", tz_name="Mars/Base")


class Packs(unittest.TestCase):
    def test_types_add_up_to_the_scored_questions(self):
        want = {"lsat": 77, "gre": 54, "gmat": 64, "sat": 90, "act": 108}
        for e in list_exams():
            for on in (None, "2027-09-01"):
                p = load_exam(e, on=on)
                for s in p.sections:
                    self.assertAlmostEqual(sum(t["test_weight"] for t in p.types if t["section"] == s["id"]), s["scored_questions_per_test"], places=6, msg=(e, s["id"]))
                if e in want:  # the first five; every other exam's total is its own file's
                    self.assertEqual(sum(s["scored_questions_per_test"] for s in p.sections if not s.get("optional")), want[e])
                    self.assertEqual(p.scale["scored_questions"], want[e])
                for s in p.sections:
                    self.assertTrue(s["blocks"] and all(b["questions"] > 0 and b["minutes"] > 0 for b in s["blocks"]))
                    self.assertIn(s["minutes"], (s["blocks"][0]["minutes"], sum(b["minutes"] for b in s["blocks"])))

    def test_the_lsat_changes_in_august_2027(self):
        lr = lambda on: load_exam("lsat", on=on).section_by_id["lr"]["blocks"][0]  # noqa: E731
        self.assertEqual((lr("2027-06-10")["questions"], lr("2027-06-10")["minutes"]), (25, 35))
        self.assertEqual((lr("2027-08-07")["questions"], lr("2027-08-07")["minutes"]), (32, 45))
        rc = load_exam("lsat", on="2027-08-07").section_by_id["rc"]["blocks"][0]
        self.assertEqual((rc["questions"], rc["minutes"]), (40, 52))


if __name__ == "__main__":
    unittest.main()
