"""Things a newcomer, a veteran and a breaker found by using the app. One test each, so they stay fixed."""
import contextlib
import io
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import importer, plan, sets, study, tools
from smudge.api.http import ApiError
from smudge.exams import load_exam
from smudge.mastery import build_mastery_ledger
from smudge.store import Store

NOW = datetime(2026, 9, 15, 15, tzinfo=timezone.utc)


def store_for(case, exam="gre", test_date="2026-11-14", packs=True, **profile):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    store = Store(Path(tmp.name))
    if packs:
        store.load_packs()
    store.set_profile(exam, test_date=test_date, **profile)
    with store.connect() as con:
        con.execute("UPDATE profile SET onboarded_at = '2026-09-01T00:00:00+00:00', stage = 'own'")
    return store


def attempt(k, type_, correct, day, family=None, **kw):
    section = type_.split(".")[0]
    return {"id": f"a{k}", "question_id": f"q{k}", "family": family or f"f{k}", "session_id": f"s{day}", "answered_at": (NOW - timedelta(days=day, seconds=-k)).isoformat(), "correct": correct,
            "seconds": 60, "clock": "untimed", "mode": "drill", "first_sight": True, "aided": False, "confidence": None, "section": section, "qtype": type_, "subtype": None, "difficulty": 2,
            "p_takers": None} | kw


def do(rec, s, right=lambda card: True, upto=None):
    """Answer a dealt set."""
    for c in s["cards"][:upto]:
        it = Store.row_item(rec.con.execute("SELECT * FROM questions WHERE id = ?", (c["question"]["id"],)).fetchone())
        sets.shown(rec, s["id"], c["pos"])
        ok = right(c)
        wrong = next((x["id"] for x in it["choices"] or [] if x["id"] != it["key"]), "999999") if it["response"]["kind"] == "one" else None
        given = it["key"] if ok or wrong is None else wrong
        if it["response"]["kind"] in ("number", "numeric") and isinstance(given, dict):
            given = given.get("value")
        sets.answer(rec, s["id"], pos=c["pos"], given=given, seconds=40)


class NewNumbers(unittest.TestCase):
    def test_practising_an_idea_again_never_makes_a_topic_look_worse(self):
        gre, t = load_exam("gre"), "quant.algebra"
        first = [attempt(k, t, k % 11 not in (0, 3, 5, 8), 9) for k in range(11)]                          # 7 of 11
        cell = lambda rows: next(c for c in build_mastery_ledger(rows, gre, now=NOW)["types"] if c["type_id"] == t)  # noqa: E731
        before = cell(first)
        again = [attempt(100 + k, t, k % 5 != 0, 4, family=f"f{k % 11}", first_sight=False) for k in range(25)]     # the same ideas, new numbers, 20 of 25 right
        after = cell(first + again)
        self.assertEqual(after["closes_n"], before["closes_n"])
        self.assertEqual((after["estimate"], after["misses"]), (before["estimate"], before["misses"]))

class TwoTabs(unittest.TestCase):
    def test_paging_in_a_second_tab_keeps_the_first_tabs_answers(self):
        store = store_for(self, "sat")
        with sets.opened(store) as rec:
            s = sets.start_section(rec, section="rw", factor=1.0)
            sets.begin(rec, s["id"])
            for pos in range(4):
                sets.answer(rec, s["id"], pos=pos, given="B", seconds=30)
            for pos in range(4):
                self.assertEqual(sets.answer(rec, s["id"], pos=pos, given=None, seconds=32)["given"], "B")      # an old page sends its blank
                self.assertEqual(sets.answer(rec, s["id"], pos=pos, seconds=33)["given"], "B")
            v = sets.view(rec, s["id"])
            self.assertEqual([(c["given"], c["seconds"]) for c in v["cards"][:4]], [("B", 33)] * 4)
            sets.answer(rec, s["id"], pos=0, given=None, clear=True)
            self.assertIsNone(sets.view(rec, s["id"])["cards"][0]["given"])

    def test_an_untimed_second_tab_is_told_what_is_on_record(self):
        store = store_for(self, "sat")
        with sets.opened(store) as rec:
            s = sets.start(rec, intent="new", scope="rw", n=2)
            first = sets.answer(rec, s["id"], pos=0, given="A", seconds=5)
            self.assertEqual(sets.answer(rec, s["id"], pos=0, given="C", seconds=9)["given"], first["given"])

    def test_leaving_keeps_the_draft_and_the_time(self):
        store = store_for(self)
        with sets.opened(store) as rec:
            s = sets.start(rec, intent="new", scope="quant.arithmetic", n=3)
            sets.patch_card(rec, s["id"], 0, {"given": "8", "seconds": 15})
            sets.patch_card(rec, s["id"], 0, {"seconds": 1})
            c = sets.view(rec, s["id"])["cards"][0]
            self.assertEqual((c["given"], c["seconds"], c["state"]), ("8", 15, "waiting"))
            self.assertEqual(sets.open_sets(rec)[0]["left"], 3)


class TimedSections(unittest.TestCase):
    def test_a_section_never_started_keeps_nothing_and_shows_nothing(self):
        store = store_for(self, "sat")
        with sets.opened(store) as rec:
            before = sets.bank_of(rec).count("rw")
            s = sets.start_section(rec, section="rw", factor=1.0)
            self.assertEqual(sets.bank_of(rec).count("rw"), before)
            self.assertEqual(sets.open_sets(rec), [])
            out = sets.close(rec, s["id"])
            self.assertEqual((out["answered"], out["cards"]), (0, []))
            with self.assertRaises(ApiError):
                sets.view(rec, s["id"])

    def test_the_tutor_keeps_the_key_during_blind_review(self):
        from smudge.chat.adapter import SmudgeHost
        store = store_for(self, "sat")
        with sets.opened(store) as rec:
            s = sets.start_section(rec, section="math", factor=1.0)
            sets.begin(rec, s["id"])
            sets.finish(rec, s["id"], blind=True)
        host, qid = SmudgeHost(store), next(c["question"]["id"] for c in s["cards"] if c["question"]["response"]["kind"] == "one")
        out, _ = host.call("read", {"id": qid, "asked_twice": True}, {"id": "t", "last_screen": None, "about_json": None})
        self.assertIn("Hidden", json.loads(out)["key"])
        self.assertNotIn("explanation", json.loads(out))
        with self.assertRaises(ApiError):
            host.answer(qid, "A")

    def test_the_clock_is_blamed_only_for_rushed_answers(self):
        store = store_for(self, "sat")
        with sets.opened(store, NOW) as rec:
            s = sets.start_section(rec, section="rw", factor=1.0)
            sets.begin(rec, s["id"])
        with sets.opened(store, NOW + timedelta(seconds=25)) as rec:
            for c in s["cards"][1:]:
                sets.answer(rec, s["id"], pos=c["pos"], given="A", seconds=1)
            sets.finish(rec, s["id"], blind=True)
            key = {r[0]: json.loads(r[1]) for r in rec.con.execute("SELECT id, key_json FROM questions")}
            wrong = next(c for c in s["cards"][1:] if key[c["question"]["id"]] != "A")
            sets.answer(rec, s["id"], pos=wrong["pos"], given=key[wrong["question"]["id"]])
            sets.finish(rec, s["id"], blind=False)
            t = sets.result(rec, s["id"])["timed"]
        self.assertEqual((t["looked_again"], t["fixed"], t["rushed"]), (1, 1, 0))


class KeptForTheClock(unittest.TestCase):
    def test_drills_leave_enough_for_a_timed_answer(self):
        store = store_for(self, "sat")
        with sets.opened(store) as rec:
            t = "rw.craft_structure"
            while sets.bank_of(rec).count(t):
                do(rec, sets.start(rec, intent="new", scope=t, n=20))
            bank = sets.bank_of(rec)
            self.assertGreaterEqual(bank.count(t, "test"), 2)
            s = sets.start_section(rec, section="rw", factor=1.0)
            self.assertGreaterEqual(sum(c["question"]["type"] == t for c in s["cards"]), 1)


class HonestProgress(unittest.TestCase):
    def test_never_asks_for_more_answers_than_there_are(self):
        for exam in ("gre", "sat", "lsat"):
            store = store_for(self, exam)
            with sets.opened(store) as rec:
                bank = sets.bank_of(rec)
                for t in rec.progress()["topics"]:
                    self.assertEqual(t["left"], bank.count(t["scope"]))
                    self.assertEqual(bool(t["short"]), t["need"] > t["left"], t)

    def test_the_week_is_not_called_done_while_the_plan_has_more(self):
        store = store_for(self, "gre", test_date=None)
        with sets.opened(store) as rec:
            for scope, n in (x for w in plan.plan(rec)["weeks"][:1] for x in [(i["scope"], i["n"]) for i in w["items"] if i.get("scope")]):
                do(rec, sets.start(rec, intent="new", scope=scope, n=n))
            rec = type(rec).of(store, rec.con)
            day, open_ = plan.today(rec), [i["text"] for i in plan.plan(rec)["weeks"][0]["items"] if not i["done"]]
        self.assertIn("100 words", open_)
        self.assertEqual(day["why"], "This week's sets are done. More, if you have the time.")

    def test_a_gap_that_cannot_be_closed_here_says_so(self):
        store, rnd = store_for(self), random.Random(4)
        with sets.opened(store) as rec:
            while sets.bank_of(rec).count("verbal.rc"):
                do(rec, sets.start(rec, intent="new", scope="verbal.rc", n=20), right=lambda c: rnd.random() < .3)
            rec = type(rec).of(store, rec.con)
            t = next(t for t in rec.progress()["topics"] if t["scope"] == "verbal.rc")
            self.assertIn("too few to close it", t["closes"])
            steps = sets.start(rec, intent="new", scope="verbal.rc")["next"]
            self.assertTrue({"source", "tutor"} <= {x["do"] for x in steps}, steps)
            self.assertNotIn("in a row", t["closes"])

    def test_the_missing_answers_name_their_section(self):
        store = store_for(self)
        with sets.opened(store) as rec:
            do(rec, sets.start(rec, intent="new", scope="verbal", n=30))
            p = type(rec).of(store, rec.con).progress()
        self.assertEqual([(n["name"], n["need"]) for n in p["needs"]], [("Quant", 10)])

    def test_an_old_record_is_counted_and_said(self):
        store = store_for(self, "lsat")
        with sets.opened(store, NOW) as rec:
            importer.log(rec, [{"scope": "lr.flaw", "correct": k % 2 == 0, "at": (NOW - timedelta(days=70 if k < 15 else 5)).isoformat(), "site": "Site", "ref": str(k)} for k in range(20)])
            rec = type(rec).of(store, rec.con, NOW)
            p = rec.progress()
            t = next(t for t in p["topics"] if t["scope"] == "lr.flaw")
            self.assertEqual((p["answered"], p["recent"], t["answered"], t["all"]), (20, {"days": 45, "answered": 5, "older": 15}, 20, {"right": 10, "answered": 20}))
            self.assertEqual([m["month"] for m in t["months"]], ["2026-07", "2026-09"])
            about = study.about(rec, None)
            self.assertIn("10 wrong of 20", about["whole_record"]["most_missed"][0])
            self.assertEqual(about["misses"]["due"], 0)
            self.assertEqual(study.review(rec, "due")["misses"], [])
            self.assertEqual(study.review(rec, "elsewhere")["elsewhere"], 8)         # the two new ones right last week closed the two oldest misses


class OneLikeThis(unittest.TestCase):
    def test_new_numbers_are_written_when_every_shipped_copy_was_met(self):
        store = store_for(self, "sat")
        with sets.opened(store) as rec:
            fam = rec.con.execute("SELECT family FROM questions WHERE id LIKE 'sat-no-solution-%'").fetchone()[0]
            for q in rec.con.execute("SELECT id, family, type, subtype FROM questions WHERE exam_id = 'sat' AND section = 'math'").fetchall():
                rec.con.execute("INSERT INTO exposures(family, question_id, at, kind) VALUES (?, ?, '2026-09-01T00:00:00+00:00', 'shown')", (q["family"], q["id"]))
            qid = rec.con.execute("SELECT id FROM questions WHERE family = ?", (fam,)).fetchone()[0]
            s = study.like(rec, qid, "tap-1")
            self.assertEqual(len(s["cards"]), 1)
            self.assertEqual(rec.con.execute("SELECT family FROM questions WHERE id = ?", (s["cards"][0]["question"]["id"],)).fetchone()[0], fam)

class Plan(unittest.TestCase):
    def test_no_question_is_promised_twice(self):
        for exam in ("gre", "sat", "lsat", "gmat", "act"):
            store = store_for(self, exam)
            with sets.opened(store, NOW) as rec:
                p, bank = plan.plan(rec), sets.bank_of(rec)
                promised = {}
                for w in p["weeks"]:
                    for i in w["items"]:
                        if i.get("scope"):
                            promised[i["scope"]] = promised.get(i["scope"], 0) + i["n"]
                self.assertTrue(promised)
                for t, n in promised.items():
                    self.assertLessEqual(n, bank.count(t), (exam, t))
                self.assertGreaterEqual(sum(any(i.get("scope") for i in w["items"]) for w in p["weeks"]), 5, exam)      # spread, not all in week one
                self.assertGreater(max(len({i["scope"] for i in w["items"] if i.get("scope")}) for w in p["weeks"]), 1)

    def test_today_mixes_topics_and_ends_the_first_set_with_the_same_row(self):
        store = store_for(self)
        with sets.opened(store, NOW) as rec:
            s = sets.start(rec, intent="first")
            do(rec, s, right=lambda c: c["pos"] % 2 == 0)
            rec = type(rec).of(store, rec.con, NOW)
            r, t = sets.result(rec, s["id"]), plan.today(rec)
            self.assertEqual(r["today"]["title"], t["main"]["title"])
            self.assertEqual((r["more"]["scope"], r["more"]["n"]), (t["main"]["start"]["scope"], t["main"]["start"]["n"]))
            scopes = []
            for _ in range(3):
                rec = type(rec).of(store, rec.con, NOW)
                main = plan.today(rec)["main"]
                scopes.append(main["start"]["scope"])
                do(rec, sets.start(rec, **main["start"]))
            self.assertEqual(len(set(scopes)), 3, scopes)

    def test_it_never_asks_for_more_answers_than_are_left(self):
        store = store_for(self)
        with sets.opened(store, NOW) as rec:
            do(rec, sets.start(rec, intent="new", scope="quant.word_problems", n=1))
            rec = type(rec).of(store, rec.con, NOW)
            self.assertNotIn("more answers", plan._why(rec, "quant.word_problems", 4, True))

    def test_a_set_opened_and_left_is_offered_again(self):
        store = store_for(self, "lsat")
        with sets.opened(store, NOW) as rec:
            do(rec, sets.start(rec, intent="new", scope="rc", n=2))
            s = sets.start(rec, intent="new", scope="lr.flaw", n=10)
            m = plan.today(type(rec).of(store, rec.con, NOW))["main"]
            self.assertEqual(sets.bank_of(rec).waiting("lr.flaw"), 10)
        self.assertEqual((m["kind"], m["to"].rpartition("/")[2], m["meta"]), ("continue", s["id"], "10 left"))

    def test_one_question_from_the_tutor_does_not_take_over_the_day(self):
        store = store_for(self, "gre")
        with sets.opened(store) as rec:
            do(rec, sets.start(rec, intent="new", scope="verbal.se", n=5))
            before = plan.today(type(rec).of(store, rec.con))["main"]["id"]
        tools.act(store, do="like", question_id="gre-tc-amendments")
        with sets.opened(store) as rec:
            self.assertEqual(plan.today(rec)["main"]["id"], before)
            self.assertEqual(sets.open_sets(rec), [])                       # nor pile up on Practice: it waits in the chat
            one = rec.con.execute("SELECT id FROM sets ORDER BY rowid DESC LIMIT 1").fetchone()[0]
            two = sets.start(rec, intent="new", scope="verbal.se", n=2)
            self.assertEqual([o["id"] for o in sets.open_sets(rec)], [two["id"]])
        self.assertEqual(tools.screen(store, set_id=one, pos=0)["set"]["left"], 1)

    def test_only_the_section_that_was_done_is_ticked(self):
        store = store_for(self, "lsat")
        with sets.opened(store, NOW) as rec:
            importer.log(rec, [{"scope": "lr.flaw", "correct": True, "at": NOW.isoformat(), "ref": str(k)} for k in range(30)])
            row = lambda r: next(m for m in plan.today(r)["more"] if m["kind"] == "section")  # noqa: E731
            rec = type(rec).of(store, rec.con, NOW)
            first = row(rec)
            s = sets.start_section(rec, section=first["id"].partition(":")[2], factor=1.0)
            sets.begin(rec, s["id"])
            sets.finish(rec, s["id"], blind=False)
            after = row(type(rec).of(store, rec.con, NOW))
        self.assertNotEqual(after["id"], first["id"])
        self.assertFalse(after["done"])

class BringARecord(unittest.TestCase):
    HEAD = "Date,PrepTest,Section,Q #,Question Type,Result,My Answer,Credited Response,Time,Notes\n"
    ROWS = ("07/20/2026,PrepTest 103,2,7,Flaw,Wrong,A,D,1:48,ran out of time\n07/20/2026,PrepTest 103,3,7,Flaw,Wrong,B,C,1:02,\n"
            "08/01/2026,PrepTest 104,1,3,MBT,Right,C,C,0:50,\n08/01/2026,PrepTest 104,1,4,Main Point,Right,C,C,0:50,\n08/02/2026,PrepTest 104,1,5,Inference (LR),Wrong,E,C,0:50,\n"
            "13/45/2026,PrepTest 104,1,6,Weaken,Right,C,C,0:50,\n,PrepTest 104,1,8,Weaken,Right,C,C,0:50,\nTOTAL,,,,71%,,,,,\n08/03/2026,PrepTest 104,1,9,Juggling,Right,C,C,0:50,\n")

    def bring(self, rec, name="history.csv", text=None, columns=None, **values):
        d = importer.draft(rec, name, text or self.HEAD + self.ROWS)
        m = d["mapping"]
        for c in columns or ():
            m["columns"].pop(c, None)
        m["values"]["type"] |= values
        m["dates_sure"] = True
        return importer.commit(rec, d["id"], m, keep=False), m

    def test_the_same_answers_never_count_twice(self):
        store = store_for(self, "lsat")
        with sets.opened(store) as rec:
            d, m = self.bring(rec)
            self.assertEqual((d["ready"], d["before"]), (4, None))
            self.assertEqual(importer.commit(rec, d["id"], m, keep=True)["added"], 4)
            again, _ = self.bring(rec, "history (1).csv")
            self.assertEqual((again["ready"], again["already"], again["before"]["added"]), (0, 4, 4))
            fewer, _ = self.bring(rec, "renamed.csv", columns=("id", "note", "seconds", "section", "given"))          # other columns matched
            self.assertEqual((fewer["ready"], fewer["already"]), (0, 4))
            newer, m = self.bring(rec, "november.csv", self.HEAD + self.ROWS + "08/09/2026,PrepTest 105,1,1,Flaw,Right,C,C,0:50,\n")
            self.assertEqual((newer["ready"], newer["already"]), (1, 4))
            twice = "Date,Topic,Result\n08/09/2026,Principle,Right\n08/09/2026,Principle,Right\n"
            self.assertEqual(self.bring(rec, "two.csv", twice)[0]["ready"], 2)

    def test_every_word_shows_where_it_went_and_two_sections_ask(self):
        store = store_for(self, "lsat")
        with sets.opened(store) as rec:
            d, m = self.bring(rec)
            words = {w["value"]: w for w in d["words"] if w["field"] == "type"}
            self.assertEqual({v: w["to"] for v, w in words.items() if w["sure"] and w["to"]}, {"Flaw": "lr.flaw", "MBT": "lr.must_be_true", "Inference (LR)": "lr.most_strongly_supported", "Weaken": "lr.weaken"})
            self.assertFalse(words["Main Point"]["sure"])
            self.assertIsNone(words["Juggling"]["to"])
            self.assertEqual((words["Flaw"]["rows"], d["unclear_rows"]), (2, 5))                # the line of totals is one of them
            self.assertIn("No date in this row.", [u["why"] for u in d["unclear"]])
            self.assertEqual(d["dates"], {"from": "2026-07-20", "to": "2026-08-02", "undated": 1, "day_first": False})
            d, m = self.bring(rec, **{"Main Point": "lr.main_conclusion", "Juggling": "lr.principle"})
            self.assertEqual(d["ready"], 6)
            importer.commit(rec, d["id"], m, keep=True)
            importer.undo(rec, d["id"])
            self.assertEqual(self.bring(rec)[0]["ready"], 6)                # matched by hand once, remembered

    def test_common_names(self):
        store = store_for(self, "lsat")
        with sets.opened(store) as rec:
            for word, want in {"NA": "lr.necessary_assumption", "SA": "lr.sufficient_assumption", "Method of Reasoning": "lr.method", "Flawed Reasoning": "lr.flaw", "Most Strongly Supported": "lr.most_strongly_supported",
                               "Assumption (Necessary)": "lr.necessary_assumption", "Nec. Assumption": "lr.necessary_assumption", "Suff Assumption": "lr.sufficient_assumption", "Justify the Conclusion": "lr.sufficient_assumption", "RC - Author's Attitude": "rc.author_attitude", "Point of Disagreement": "lr.point_at_issue",
                               "LR: Main Point": "lr.main_conclusion", "RC Main Point": "rc.main_point", "Paradox": "lr.resolve_paradox", "Parallel Flaw": "lr.parallel_flaw", "Role": "lr.role"}.items():
                self.assertEqual(importer.guess_type(rec, word), (want, True), word)
            self.assertEqual(importer.guess_type(rec, "Main Point", "LR"), ("lr.main_conclusion", True))

    def test_a_line_that_is_in_the_file_twice_counts_once(self):
        store = store_for(self, "lsat")
        line = "08/09/2026,PrepTest 105,1,1,Flaw,Wrong,A,C,0:50,\n"
        with sets.opened(store) as rec:
            d, m = self.bring(rec, text=self.HEAD + line + self.HEAD + line + line.replace("0:50", "1:10"))            # headings again part way down, and a second try at another pace
            self.assertEqual((d["rows"], d["ready"], d["unclear_rows"]), (3, 2, 1))
            self.assertEqual(d["unclear"], [{"row": 2, "field": "id", "value": "1", "why": "The same line as row 1. Counted once."}])
            self.assertEqual(importer.commit(rec, d["id"], m, keep=True)["added"], 2)

    def test_a_word_in_other_letters_is_the_same_word(self):
        store = store_for(self, "lsat")
        text = "Date,Topic,Result\n08/09/2026,INFERENCE,Right\n08/09/2026,Inference,Wrong\n08/09/2026,Inference ,Wrong\n08/09/2026,flaw,Wrong\n08/09/2026,FLAW,Wrong\n"
        with sets.opened(store) as rec:
            d, m = self.bring(rec, text=text)
            self.assertEqual([(w["value"], w["rows"], w["sure"]) for w in d["words"] if w["field"] == "type"], [("INFERENCE", 3, False), ("flaw", 2, True)])
            d, m = self.bring(rec, text=text, INFERENCE="rc.inference", flaw="lr.principle")
            self.assertEqual((d["ready"], d["unclear_rows"]), (5, 0))
            importer.commit(rec, d["id"], m, keep=True)
            self.assertEqual(dict(rec.con.execute("SELECT type, count(*) FROM questions WHERE origin = 'logged' GROUP BY type").fetchall()), {"rc.inference": 3, "lr.principle": 2})

    def test_a_miss_says_where_it_is(self):
        store = store_for(self, "lsat")
        with sets.opened(store) as rec:
            d, m = self.bring(rec)
            importer.commit(rec, d["id"], m, keep=True)
            ms = study.review(type(rec).of(store, rec.con), "elsewhere")["misses"]
        self.assertEqual({x["title"] for x in ms}, {"PrepTest 103, section 3, question 7", "PrepTest 103, section 2, question 7", "PrepTest 104, section 1, question 5"})
        two = next(x for x in ms if "section 2" in x["title"])
        self.assertEqual(two["logged"], {"site": "history", "test": "PrepTest 103", "section": "2", "number": "7", "given": "A", "key": "D", "seconds": 108})
        self.assertEqual(two["note"], "ran out of time")

class OneCopyRunning(unittest.TestCase):
    def test_a_second_start_opens_the_first_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = lambda: subprocess.Popen([sys.executable, "-m", "smudge", "--data-dir", tmp, "serve", "--port", "0", "--no-open"], stdout=subprocess.PIPE, text=True, env=os.environ | {"PYTHONUNBUFFERED": "1"})  # noqa: E731
            a = run()
            try:
                line = a.stdout.readline()
                self.assertIn("is running at", line)
                b = run()
                out, _ = b.communicate(timeout=30)
                self.assertIn("already running at " + line.split()[-1], out)
                self.assertEqual(b.returncode, 0)
            finally:
                a.terminate()
                a.wait()
                a.stdout.close()

    def test_damaged_records_say_what_to_do(self):
        from smudge import cli, db
        with tempfile.TemporaryDirectory() as tmp:
            tmp = str(Path(tmp).resolve())
            path = Store(Path(tmp)).db_path
            self.assertTrue(db.back_up(path))
            path.write_text("not a database at all, just some words that are long enough to be read as a header")
            for w in Path(tmp).glob("*.db-*"):
                w.unlink()
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(["--data-dir", tmp, "status"]), 1)
                self.assertEqual(cli.main(["--data-dir", tmp, "restore"]), 0)
                self.assertEqual(cli.main(["--data-dir", tmp, "status"]), 0)
            self.assertIn(str(path), err.getvalue())
            self.assertIn("restore", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())
            self.assertEqual(len(list(Path(tmp).glob("*-set-aside-*.db"))), 1)

    @unittest.skipIf(os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a folder this user cannot write")
    def test_a_folder_it_cannot_write_is_named(self):
        from smudge import cli
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp).chmod(0o500)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["--data-dir", tmp, "status"]), 1)
            Path(tmp).chmod(0o700)
        self.assertIn("cannot write to", err.getvalue())

    @unittest.skipIf(os.name == "nt", "Windows keeps a home folder private itself")
    def test_a_new_record_folder_is_only_for_its_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            Store(Path(tmp) / "new")
            self.assertEqual((Path(tmp) / "new").stat().st_mode & 0o777, 0o700)


class TwoRecords(unittest.TestCase):
    def test_the_sample_in_one_tab_leaves_the_other_alone(self):
        from smudge.api.http import App, Request
        from smudge.api import notes, state
        store = store_for(self, "lsat", packs=False)
        app = App(store, {})
        req = lambda who, **body: Request(app, "POST", "/", {}, {}, {"X-Record": who} if who else {}, json.dumps(body).encode())  # noqa: E731
        self.assertTrue(state.sample(req("own", on=True))["sample"])
        self.assertFalse(state.get_state(req("own"))["sample"])
        self.assertTrue(state.get_state(req(None))["sample"])
        self.assertEqual(Request(app, "GET", "/", {}, {"record": "own"}, {}).whose, "own")          # the chat's streams
        notes.add(req("own", text="mine")) if hasattr(notes, "add") else notes.add_note(req("own", text="mine"))
        with store.connect() as con:
            self.assertEqual(con.execute("SELECT text FROM notes").fetchone()[0], "mine")
        self.assertFalse(state.sample(req("sample", on=False))["sample"])
        self.assertTrue(state.get_state(req("sample"))["sample"])
        with self.assertRaises(ApiError):
            Request(App(store, {}), "GET", "/", {}, {}, {"X-Record": "sample"}).store

class Maths(unittest.TestCase):
    def test_a_gre_section_opens_with_comparisons(self):
        store = store_for(self)
        with sets.opened(store) as rec:
            s = sets.start_section(rec, section="quant", factor=1.0)
        kinds = ["Quantity A" in json.dumps(c["question"]["choices"] or "") for c in s["cards"]]
        self.assertEqual((len(kinds), kinds[:4], sum(kinds), len({c["question"]["id"] for c in s["cards"]})), (12, [True] * 4, 4, 12))

    def test_every_test_has_hard_questions_and_enough_ideas_for_a_section(self):
        from smudge.quant import templates
        for exam, section, least in (("gre", "quant", 60), ("gmat", "quant", 37), ("sat", "math", 55), ("act", "math", 45)):
            ts = [t for t in templates(exam) if t.section == section]
            self.assertGreaterEqual(len(ts), least, exam)
            self.assertGreaterEqual(sum(t.difficulty == 4 for t in ts), 5, exam)

    def test_two_prices_never_prints_its_answer(self):
        from smudge.quant import TEMPLATES, build
        for seed in range(3000):
            it = build(TEMPLATES["gmat-two-prices"], seed)
            if it:
                key = next(c["text"] for c in it["choices"] if c["id"] == it["key"])
                self.assertNotIn(f"cost {key.replace('$', chr(92) + '$')} ", it["stem"].replace(",", " ").replace(".", " "), it["stem"])

    def test_the_true_or_false_table_has_no_favourite_pattern(self):
        from collections import Counter
        from smudge.quant import TEMPLATES, build
        got = Counter("".join(it["key"][s] for s in "abc") for seed in range(400) if (it := build(TEMPLATES["gmat-table-true-or-false"], seed)))
        self.assertEqual(len(got), 8, got)
        self.assertLess(max(got.values()), 2 * min(got.values()) + 20, got)


if __name__ == "__main__":
    unittest.main()
