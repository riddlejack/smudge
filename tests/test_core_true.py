"""What the student sees is true: right after a correction, before noon, with totals typed in, when questions run out, and when a clock runs elsewhere."""
from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import importer, plan, sets, study
from smudge.api.http import ApiError
from smudge.store import Store

NOON = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)


class True_(unittest.TestCase):
    def begin(self, exam: str = "gre") -> Store:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(Path(tmp.name))
        store.set_profile(exam, tz_name="UTC")
        store.load_packs()
        return store

    def use(self, store: Store, now: datetime = NOON):
        return sets.opened(store, now)

    # ---- 1 ----
    def test_an_answer_corrected_in_place_shows_at_once(self):
        store = self.begin()
        with self.use(store) as rec:
            importer.log(rec, [{"site": "X", "scope": "quant.algebra", "correct": k > 7, "at": "2026-12-20"} for k in range(10)])
        with self.use(store) as rec:
            self.assertEqual((sum(r["correct"] for r in rec.rows), len(rec.misses), rec.cells["quant.algebra"]["first_right"]), (2, 8, 2))
        with self.use(store) as rec:
            rec.con.execute("UPDATE answers SET correct = 1 - correct")
        with self.use(store) as rec:
            self.assertEqual((sum(r["correct"] for r in rec.rows), len(rec.misses), rec.cells["quant.algebra"]["first_right"]), (8, 2, 8))
            rec.con.execute("UPDATE questions SET type = 'quant.geometry' WHERE origin = 'logged'")
        with self.use(store) as rec:
            self.assertEqual({r["qtype"] for r in rec.rows}, {"quant.geometry"})
            self.assertEqual((rec.cells["quant.algebra"]["first_looks"], rec.cells["quant.geometry"]["first_looks"]), (0, 10))

    def test_reading_an_import_again_the_other_way_round_shows_at_once(self):
        store = self.begin()
        text = "Topic,Date,Got it wrong\n" + "".join(f"Algebra,2026-12-{k + 1:02d},{'n' if k < 4 else 'y'}\n" for k in range(12))
        with self.use(store) as rec:
            d = importer.draft(rec, "a.csv", text)
            m = d["mapping"] | {"result": {"column": "Got it wrong", "flip": False}, "dates_sure": True}
            importer.commit(rec, d["id"], m, keep=True)
        with self.use(store) as rec:
            was = sum(r["correct"] for r in rec.rows)
            d = importer.draft(rec, "a.csv", text)
            importer.commit(rec, d["id"], d["mapping"] | {"result": {"column": "Got it wrong", "flip": True}, "dates_sure": True}, keep=True, replace=True)
        with self.use(store) as rec:
            self.assertEqual((was, sum(r["correct"] for r in rec.rows)), (4, 8))

    # ---- 2 ----
    def test_a_key_of_true_and_false_is_a_key(self):
        store = self.begin()
        for a, b in (("TRUE", "FALSE"), ("T", "F"), ("Yes", "No"), ("y", "n")):
            for third in (None, "Not given"):
                given, key = [a, b, a, b, a], [b, b, a, a, third or b]
                text = "Topic,Date,Your answer,Correct\n" + "".join(f"Algebra,2026-12-0{k + 1},{g},{c}\n" for k, (g, c) in enumerate(zip(given, key)))
                with self.use(store) as rec:
                    d = importer.draft(rec, "tf.csv", text)
                    self.assertEqual((d["mapping"]["columns"].get("key"), d["mapping"]["columns"].get("correct"), d["ready"] + d["waiting"], d["missed"]), ("Correct", None, 5, 3), (a, third))

    def test_correct_with_the_same_words_is_put_to_the_student_and_both_readings_save(self):
        rows = [("TRUE", "TRUE"), ("FALSE", "FALSE"), ("FALSE", "TRUE"), ("TRUE", "FALSE"), ("FALSE", "FALSE")]
        want = {"key": [True, True, False, False, True], "mark": [True, False, True, False, False]}
        for a, b in (("TRUE", "FALSE"), ("T", "F"), ("Yes", "No"), ("y", "n")):
            word = {"TRUE": a, "FALSE": b}
            text = "Topic,Date,Your answer,Correct\n" + "".join(f"Algebra,2026-12-0{k + 1},{word[g]},{c if a != 'T' else word[c]}\n".replace("TRUE", a).replace("FALSE", b) for k, (g, c) in enumerate(rows))
            for reading, right in want.items():
                store = self.begin()
                with self.use(store) as rec:
                    d = importer.draft(rec, "tf.csv", text)
                    self.assertEqual((d["ready"], d["waiting"], [x["kind"] for x in d["asks"]]), (0, 5, ["key"]))
                    ask = d["asks"][0]
                    self.assertEqual((ask["column"], ask["given"], ask["key"], ask["mark"]), ("Correct", "Your answer", {"right": 3, "missed": 2}, {"right": 2, "missed": 3}))
                    self.assertEqual(ask["rows"], [{"given": b, "correct": b, "key": True, "mark": False}, {"given": b, "correct": a, "key": False, "mark": True}])       # the ones the readings differ on
                    for m in (None, d["mapping"], d["mapping"] | {"result": {"column": "Correct", "flip": False}}, d["mapping"] | {"correct_is": {"column": "Other", "as": "key"}}, d["mapping"] | {"correct_is": {"column": "Correct", "as": "?"}}):
                        with self.assertRaises(ApiError) as e:
                            importer.commit(rec, d["id"], m, keep=True)
                        self.assertEqual(e.exception.code, "confirm")
                    self.assertEqual(rec.con.execute("SELECT count(*) FROM answers").fetchone()[0], 0)
                    got = importer.commit(rec, d["id"], d["mapping"] | {"correct_is": {"column": "Correct", "as": reading}}, keep=True)
                    self.assertEqual((got["added"], got["missed"]), (5, 5 - sum(right)))
                with self.use(store) as rec:
                    self.assertEqual([r["correct"] for r in rec.rows], right, (a, reading))

    def test_a_separate_result_column_settles_it(self):
        store = self.begin()
        with self.use(store) as rec:
            for name in ("Result", "Score"):
                d = importer.draft(rec, f"{name}.csv", f"Topic,Date,Your answer,Correct,{name}\nAlgebra,2026-12-01,TRUE,FALSE,Incorrect\nAlgebra,2026-12-02,FALSE,FALSE,Correct\n")
                self.assertEqual((d["asks"], d["ready"], d["missed"]), ([], 2, 1), name)

    def test_marks_beside_answers_of_yes_and_no_are_asked_about(self):
        store = self.begin()
        with self.use(store) as rec:
            d = importer.draft(rec, "m.csv", "Topic,Date,Your answer,Correct\nAlgebra,2026-12-01,TRUE,Yes\nAlgebra,2026-12-02,FALSE,No\n")
            self.assertEqual((d["ready"], [x["kind"] for x in d["asks"]]), (0, ["result"]))
            d = importer.draft(rec, "n.csv", "Topic,Date,Your answer,Correct\nAlgebra,2026-12-01,B,Yes\nAlgebra,2026-12-02,C,No\n")
            self.assertEqual((d["ready"], d["asks"]), (2, []))                       # letters picked: nothing else "Yes" could mean

    # ---- 3 and 4 ----
    def test_totals_typed_before_noon_count_now(self):
        store, early = self.begin(), NOON.replace(hour=8)
        with self.use(store, early) as rec:
            importer.totals(rec, "X", [{"scope": "quant.algebra", "right": 60, "n": 90}], "2026-12-22")
            importer.log(rec, [{"site": "X", "scope": "quant.geometry", "correct": True, "at": "2026-12-22"}])
        with self.use(store, early) as rec:
            self.assertEqual((rec.cells["quant.algebra"]["first_looks"], rec.cells["quant.algebra"]["first_right"], rec.cells["quant.geometry"]["first_looks"]), (90, 60, 1))

    def test_totals_are_not_todays_work_nor_the_plans(self):
        store = self.begin()
        with self.use(store) as rec:
            fresh = {i["text"] for i in plan.plan(rec)["weeks"][0]["items"]}
            self.assertTrue(fresh)
            importer.totals(rec, "X", [{"scope": t["id"], "right": 60, "n": 90} for t in rec.pack.types], None, so_far=True)
        with self.use(store) as rec:
            t, p = plan.today(rec), plan.plan(rec)["weeks"][0]
            self.assertEqual((t["week"]["answered"], [i for i in p["items"] if i["done"]]), (0, []))
            stock = {t: sets.bank_of(rec).count(t) for t in rec.names.all}
            self.assertTrue(all(i["n"] <= stock[i["scope"]] for i in p["items"] if i.get("n")))
            self.assertEqual({len(r) for r in study.everything(rec)["answers"]}, {10})
            self.assertEqual({r[9] for r in study.everything(rec)["answers"]}, {1})
            self.assertEqual(rec.cells["quant.algebra"]["first_looks"], 90)           # the topic's rate has them

    def test_an_exam_with_no_questions_is_promised_none(self):
        store = self.begin("nclex-rn")
        with self.use(store) as rec:
            self.assertEqual(sets.bank_of(rec).count(None, "test"), 0)
            importer.totals(rec, "X", [{"scope": t["id"], "right": 30, "n": 60} for t in rec.pack.types], None, so_far=True)
            importer.log(rec, [{"site": "X", "scope": rec.pack.types[0]["id"], "correct": k % 2 == 0, "at": "2026-12-22"} for k in range(20)])
        with self.use(store) as rec:
            for w in plan.plan(rec)["weeks"]:
                for i in w["items"]:
                    self.assertNotRegex(i["text"], r"\d+ new|^\d+ timed sections?$")

    # ---- 5 ----
    def test_questions_kept_for_a_section_that_cannot_run_are_let_go(self):
        store = self.begin("mcat")
        for _ in range(60):
            with self.use(store) as rec:
                bank = sets.bank_of(rec)
                if not (left := bank.pool(None, "new")):
                    break
                for q in left:
                    rec.con.execute("INSERT INTO exposures(family, question_id, at, kind, correct) VALUES (?,?,?,'answered',1)", (q.family, q.id, NOON.isoformat()))
        with self.use(store) as rec:
            bank = sets.bank_of(rec)
            for s in rec.pack.sections:
                n = bank.count(s["id"], "test")
                self.assertTrue(n == 0 or sets.start_section(rec, section=s["id"], factor=1)["cards"], f"{s['id']}: {n} held for a section that is not dealt")

    # ---- 6 and 7 ----
    def section(self, store: Store):
        with self.use(store) as rec:
            sid = sets.start_section(rec, section=rec.pack.sections[0]["id"], factor=1, request="a")["id"]
            sets.section_do(rec, sid, "start") if hasattr(sets, "section_do") else rec.con.execute("UPDATE sections SET state='running', started_at=?, deadline_at=? WHERE id=?", (sets.iso_utc(NOON), sets.iso_utc(NOON + timedelta(minutes=30)), sid))
            return sid, rec.con.execute("SELECT name FROM sections").fetchone()[0]

    def test_a_clock_running_in_another_exam_is_named_with_the_way_there(self):
        store = self.begin("lsat")
        sid, name = self.section(store)
        store.set_profile("gre", tz_name="UTC")
        with self.assertRaises(ApiError) as e, self.use(store) as rec:
            sets.start_section(rec, section="quant", factor=1, request="b")
        said = e.exception.body()["error"]
        self.assertIn(name, said["message"])
        self.assertIn("LSAT", said["message"])
        self.assertEqual((said["code"], said["to"], said["exam"]), ("timed", f"/set/{sid}", "lsat"))

    def test_today_says_when_time_ran_out(self):
        store = self.begin("lsat")
        sid, _ = self.section(store)
        with self.use(store, NOON + timedelta(minutes=10)) as rec:
            self.assertEqual(plan.today(rec)["why"], "The clock is running.")
        with self.use(store, NOON + timedelta(hours=2)) as rec:
            t = plan.today(rec)
            self.assertEqual((t["why"], t["main"]["meta"]), ("Time ran out. Blind review is open.", "your answers are in"))
            rec.con.execute("UPDATE sections SET ended_at = ? WHERE id = ?", (sets.iso_utc(NOON + timedelta(minutes=9)), sid))       # ended by hand, some left blank
        with self.use(store, NOON + timedelta(hours=2)) as rec:
            self.assertEqual(plan.today(rec)["why"], "Blind review is open.")


if __name__ == "__main__":
    unittest.main()
