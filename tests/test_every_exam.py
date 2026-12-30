"""Every page works for every exam: ours, an outline with no questions, and one the student added. No page may know an exam by name."""
from __future__ import annotations

import json

from smudge import own
from smudge.exams import list_exams, load_exam
from smudge.items import grade
from tests.test_core_api import Http
from tests.test_own_exam import OUTLINE

PAGES = ("/api/state", "/api/today", "/api/plan", "/api/practice", "/api/tests", "/api/progress", "/api/review?state=due", "/api/sources", "/api/words", "/api/imports")


class EveryExam(Http):
    bank = 0

    def test_every_page_opens_empty_and_with_logged_work(self):
        mine = own.save(self.store, own.by_hand(OUTLINE, "Barista"), OUTLINE, "pasted text", None).id
        for eid in [*list_exams(), mine]:
            with self.subTest(exam=eid):
                self.call("POST", "/api/onboarding", {"exam": eid, "stage": "own", "test_date": "2099-06-01", "timezone": "America/New_York"})
                for page in PAGES:
                    self.call("GET", page)
                t = load_exam(eid, self.store.custom_exams_dir).types[0]["id"]
                got = self.call("POST", "/api/log", {"answers": [{"site": "A course", "scope": t, "correct": n % 3 == 0} for n in range(12)]})
                self.assertEqual(got["added"], 12)
                for page in PAGES:
                    self.call("GET", page)
                self.assertTrue(self.call("GET", f"/api/exams/{eid}")["sources"])

    def test_an_outline_is_never_sent_to_a_set_it_has_not_got(self):
        for eid, step in (("nclex-rn", "See official practice"), ("gre", "Get a free official test")):
            self.assertEqual(load_exam(eid).official_step, step)
        self.call("POST", "/api/onboarding", {"exam": "nclex-rn", "stage": "own", "timezone": "America/New_York"})
        main = self.call("GET", "/api/today")["main"]
        self.assertEqual((main["title"], main["to"], main.get("start")), ("Log practice from anywhere", "/sources#record", None))
        self.call("POST", "/api/log", {"answers": [{"site": "A course", "scope": load_exam("nclex-rn").types[0]["id"], "correct": n % 2 == 0} for n in range(12)]})
        main = self.call("GET", "/api/today")["main"]                  # it is in: asking for it again every day would be wrong
        self.assertEqual((main["title"], main["to"], main.get("start")), ("Log your latest work", "/sources#record", None))

    def test_each_exam_keeps_its_own_date(self):
        self.call("POST", "/api/onboarding", {"exam": "gre", "stage": "own", "test_date": "2099-06-01", "timezone": "America/New_York"})
        self.call("PATCH", "/api/settings", {"goal": "320"})
        s = self.call("PATCH", "/api/settings", {"exam": "lsat"})
        self.assertEqual((s["profile"]["test_date"], s["profile"]["goal"]), (None, None))
        s = self.call("PATCH", "/api/settings", {"exam": "gre"})
        self.assertEqual((s["profile"]["test_date"], s["profile"]["goal"]), ("2099-06-01", "320"))


class Simulations(Http):
    bank = None

    def test_a_timed_block_deals_its_own_kind_and_never_gets_stuck(self):
        self.call("POST", "/api/onboarding", {"exam": "cpa-aud", "stage": "own", "test_date": "2099-06-01", "timezone": "America/New_York"})
        for n in range(12):
            first = self.call("POST", "/api/sets", {"intent": "first", "request": f"f{n}"})
            self.assertNotIn("form", {c["question"]["response"]["kind"] for c in first["cards"]})
            self.call("POST", f"/api/sets/{first['id']}/close", {})
        seen = []
        for n in range(4):
            got = self.call("POST", "/api/sections", {"section": "aud", "request": f"r{n}"})
            if not got["cards"]:
                break
            kinds = {c["question"]["response"]["kind"] for c in got["cards"]}
            self.assertEqual(kinds == {"form"}, "simulations" in got["title"], got["title"])
            self.assertTrue(kinds == {"form"} or "form" not in kinds, kinds)
            seen.append(got["title"])
            self.call("POST", f"/api/sections/{got['id']}/start", {})
            self.call("POST", f"/api/sections/{got['id']}/finish", {"blind": False})
        self.assertTrue(any("simulations" in t for t in seen), seen)
        self.assertGreaterEqual(len(seen), 2)

    def test_a_simulation_earns_credit_for_each_right_row(self):
        self.call("POST", "/api/onboarding", {"exam": "cpa-far", "stage": "own", "test_date": "2099-06-01", "timezone": "America/New_York"})
        offer = self.call("GET", "/api/practice")["sims"]
        self.assertGreaterEqual(offer["left"], 15)                  # what the full test needs is kept for it
        one = self.call("POST", "/api/sets", {"intent": "pick", "ids": [offer["next"]], "request": "one"})
        self.assertEqual((one["title"], len(one["cards"])), ("Simulation", 1))
        q = one["cards"][0]["question"]
        with self.store.transaction() as con:
            key = json.loads(con.execute("SELECT key_json FROM questions WHERE id = ?", (q["id"],)).fetchone()[0])
        given = {k: v["value"] if isinstance(v, dict) else v for k, v in key.items()}
        given.pop(next(iter(given)))                                # one row left blank, the rest right
        got = self.call("POST", f"/api/sets/{one['id']}/answer", {"pos": 0, "given": given, "seconds": 60, "request": "a"})
        self.assertEqual((got["correct"], sum(got["parts"].values())), (False, len(key) - 1))
        self.assertEqual(self.call("GET", f"/api/sets/{one['id']}")["cards"][0]["parts"], got["parts"])
        self.call("POST", f"/api/sets/{one['id']}/close", {})
        out = self.call("GET", f"/api/sets/{one['id']}/result")
        self.assertEqual(out["sims"], {"n": 1, "right": len(key) - 1, "of": len(key), "credit": round((len(key) - 1) / len(key), 4)})
        self.assertEqual(out["cards"][0]["rows"], [len(key) - 1, len(key)])
        week = self.call("GET", "/api/plan")["weeks"]
        self.assertIn({"text": "One simulation", "done": True}, next(w for w in week if w["now"])["items"])
        self.assertNotEqual(self.call("GET", "/api/practice")["sims"]["next"], offer["next"])
        self.call("PATCH", "/api/settings", {"exam": "lsat"})
        self.assertIsNone(self.call("GET", "/api/practice")["sims"])

    def test_a_loss_may_be_written_in_brackets(self):
        form = {"response": {"kind": "form", "slots": [{"id": "a", "label": "Net cash"}]}, "key": {"a": {"value": "-120000"}}}
        for typed, right in (("(120,000)", True), ("($120,000)", True), ("$(120000)", True), ("-120000", True), ("120000", False), ("(-120000)", False)):
            self.assertEqual(grade(form, {"a": typed})[0], right, typed)

    def test_the_clock_and_the_ways_fit_the_exam(self):
        self.call("POST", "/api/onboarding", {"exam": "cpa-aud", "stage": "own", "test_date": "2099-06-01", "timezone": "America/New_York"})
        with self.store.transaction() as con:                   # only the simulations are left
            con.execute("UPDATE questions SET retired_at = 'x' WHERE exam_id = 'cpa-aud' AND json_extract(response_json, '$.kind') != 'form'")
        got = self.call("POST", "/api/ways/build", {"scopes": [], "levels": [], "intent": "new", "n": 5, "timed": True, "request": "b"})
        self.assertGreater(got["section"]["seconds"] / len(got["cards"]), 900)
        for exam, timed in (("cpa-aud", True), ("nclex-rn", False)):
            self.call("PATCH", "/api/settings", {"exam": exam})
            ways = [w["way"] for s in self.call("GET", "/api/practice")["sections"] for t in s["topics"] for w in t["ways"]]
            self.assertEqual("timed" in ways, timed, exam)
            self.assertFalse({"cards", "lesson", "spot"} & set(ways), exam)


del Http     # its own tests run in their own file
