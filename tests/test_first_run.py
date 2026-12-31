"""The first minutes: what each kind of student is offered, that no set starts by itself, and who may have an AI write."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from smudge import own, plan
from smudge.exams import ExamPack, ExamPackError, load_exam, validate_exam_dir
from smudge.jobs import JobError
from tests.test_core_api import Http
from tests.test_own_exam import OUTLINE


class FirstRun(Http):
    bank = 0

    def start(self, exam, stage, **kw):
        self.call("POST", "/api/onboarding", {"exam": exam, "stage": stage, "timezone": "America/New_York"} | kw)
        return self.call("GET", "/api/today")

    def ids(self, t):
        return [t["main"]["id"], *(a["id"] for a in t["more"])]

    def test_a_question_with_new_numbers_is_counted_once(self):
        """The first screen says how many different questions there are, not how many times we changed the numbers."""
        with self.store.connect() as con:
            every, ideas = con.execute("SELECT count(*), count(DISTINCT family) FROM questions WHERE exam_id = 'sat' AND playable = 1 AND retired_at IS NULL").fetchone()
        self.assertGreater(every, ideas)
        self.assertEqual({r["id"]: r["questions"] for r in self.call("GET", "/api/exams")["exams"]}["sat"], ideas)

    def test_nothing_starts_until_they_say_so(self):
        for stage in ("starting", "own", "site", "again"):
            self.start("lsat", stage)
        with self.store.connect() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM sets").fetchone()[0], 0)

    def test_a_beginner_is_offered_a_first_set_and_a_lesson(self):
        with mock.patch.object(ExamPack, "start", property(lambda p: [])):
            ids = self.ids(self.start("lsat", "starting"))
            self.assertEqual(ids[0], "first")
            self.assertTrue(ids[1].startswith("learn:"))
        with mock.patch.object(ExamPack, "start", property(lambda p: ["lr.main_conclusion", "lr.flaw"])):       # someone who knows the exam said where to begin
            ids = self.ids(self.start("lsat", "starting"))
            self.assertIn(ids[0], ("learn:lr.main_conclusion", "learn:lr.flaw"))
            self.assertIn("first", ids)

    def test_someone_on_a_site_brings_it_and_a_retaker_starts_from_the_score(self):
        self.assertEqual(self.ids(self.start("gre", "site"))[0], "import")
        t = self.start("gre", "again")
        self.assertEqual((t["main"]["id"], t["main"]["to"]), ("score", "/progress#scores"))
        self.assertIn("import", self.ids(t))
        self.assertNotIn("score", self.ids(self.start("nclex-rn", "again")))            # pass or fail: there is no number to add

    def test_an_outline_says_what_works(self):
        t = self.start("nclex-rn", "starting")
        self.assertEqual(self.ids(t)[:2], ["import", "write"])
        self.assertIn("no questions of ours", t["why"])
        self.assertNotIn("first", self.ids(t))
        now = self.call("GET", "/api/plan")["weeks"][0]
        self.assertEqual((now["title"], now["items"][0]["text"]), ("Log what you do", "Ten answers from any book, site or class"))

    def test_the_first_week_is_only_the_days_they_have(self):
        new = lambda w: sum(int(i["text"].rsplit(", ", 1)[1].split()[0]) for i in w["items"] if i["text"].endswith(" new"))  # noqa: E731
        self.start("lsat", "own", test_date=(date.today() + timedelta(days=60)).isoformat())
        whole = plan._week
        with mock.patch.object(plan, "_part", lambda *a: 1):
            full = new(self.call("GET", "/api/plan")["weeks"][0])
        with mock.patch.object(plan, "_part", lambda *a: 2 / 7):
            w = self.call("GET", "/api/plan")["weeks"][0]
        self.assertIs(plan._week, whole)
        self.assertLess(new(w), full / 2)
        self.assertFalse([i for i in w["items"] if "PrepTest" in i["text"] or "timed" in i["text"]])

    def test_an_outline_by_hand_keeps_the_numbers_it_was_given(self):
        d = own.by_hand("100 questions, 3 hours 30 minutes. 75 to pass\nContracts 60%\n  Offers\nProperty 40%")
        self.assertEqual((d["questions"], d["minutes"], d["pass"], [a["name"] for a in d["areas"]]), (100, 210, "75", ["Contracts", "Property"]))
        self.assertEqual(own.by_hand("Part A 60%, 40 questions\nPart B 40%, 60 questions")["questions"], None)          # two counts: theirs to say

    def test_theirs_are_marked_once_begun(self):
        begun = lambda s: {e["id"] for e in s["exams"] if e["begun"]}  # noqa: E731
        s = self.call("POST", "/api/onboarding", {"exam": "cpa-aud", "stage": "own", "timezone": "America/New_York", "test_date": (date.today() + timedelta(days=60)).isoformat()})
        self.assertEqual(begun(s), {"cpa-aud"})
        self.assertEqual(begun(self.call("PATCH", "/api/settings", {"exam": "cpa-far"})), {"cpa-aud", "cpa-far"})

    def test_an_ai_writes_for_an_outline_and_never_beside_questions_of_ours(self):
        mine = own.save(self.store, own.by_hand(OUTLINE, "Barista"), OUTLINE, "pasted text", None).id
        for eid in ("nclex-rn", mine):
            self.assertEqual(own.may_write(self.store, eid).id, eid)
        self.assertEqual(load_exam(mine, self.store.custom_exams_dir).card()["own"]["guessed"], ["questions", "minutes"])        # stand-ins, so no page shows them as the test's own numbers
        self.assertEqual(self.ids(self.start(mine, "starting"))[:2], ["import", "write"])
        for eid in ("lsat", "sie", "nope", "../x"):
            with self.assertRaises(JobError):
                own.may_write(self.store, eid)

    def test_where_to_begin_must_be_a_topic(self):
        src = Path(load_exam("lsat").path) if hasattr(load_exam("lsat"), "path") else Path(__file__).parents[1] / "src/smudge/data/exams/lsat"
        there = Path(self.tmp.name) / "lsat"
        there.mkdir()
        for f in src.iterdir():
            (there / f.name).write_bytes(f.read_bytes())
        d = json.loads((there / "exam.json").read_text(encoding="utf-8"))
        (there / "exam.json").write_text(json.dumps(d | {"know": [{"text": "No source"}]}))
        with self.assertRaises(ExamPackError):
            validate_exam_dir(there)
        for start, ok in ((["lr.flaw"], True), (["lr.nope"], False), ("lr.flaw", False)):
            (there / "exam.json").write_text(json.dumps(d | {"start": start}))
            if ok:
                self.assertEqual(validate_exam_dir(there).start, start)
            else:
                with self.assertRaises(ExamPackError):
                    validate_exam_dir(there)
