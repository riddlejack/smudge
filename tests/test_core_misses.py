"""What closes a miss: a different question on the same idea, new and without help, right on a later day. One answer closes one miss."""
from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import sets, study, ways_run
from smudge.store import Store

NOW = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)


class Closing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name))
        self.store.set_profile("gre", tz_name="UTC")
        self.store.load_packs()
        self.n = 0

    def go(self, *steps):
        """steps: (question, days ago, right, extra columns). Returns {question: state} and the open record's `everything`."""
        with sets.opened(self.store, NOW) as rec:
            for q, ago, right, *more in steps:
                self.n += 1
                at = (NOW - timedelta(days=ago)).isoformat()
                row = {"id": f"x{self.n}", "question_id": q["id"], "family": q["family"], "exam_id": "gre", "session_id": "s", "answered_at": at, "correct": int(right), "seconds": 60, "clock": "untimed", "mode": "drill",
                       "first_sight": 1, "source": "app"} | (more[0] if more else {})
                rec.con.execute(f"INSERT INTO answers({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))
                rec.con.execute("INSERT INTO exposures(family, question_id, at, kind, correct) VALUES (?,?,?,'answered',?)", (q["family"], q["id"], at, int(right)))
            rec = type(rec).of(self.store, rec.con, NOW)
            return {m["question_id"]: m["state"] for m in rec.misses.values()}, study.everything(rec), sets.bank_of(rec).count(None, "redo")

    def pick(self, idea, n):
        with self.store.transaction() as con:
            t, _, u = idea.rpartition(".")
            return [dict(r) for r in con.execute("SELECT id, family FROM questions WHERE exam_id = 'gre' AND type = ? AND subtype = ? GROUP BY family ORDER BY id LIMIT ?", (t, u, n))]

    def test_a_redo_is_half_of_it_and_a_new_one_on_a_later_day_is_the_rest(self):
        a, b, c = self.pick("quant.algebra.inequalities", 3)
        self.assertEqual(self.go((a, 6, 0))[0], {a["id"]: "due"})
        states, _, redo = self.go((a, 3, 1, {"first_sight": 0}))
        self.assertEqual((states, redo), ({a["id"]: "prove"}, 0))
        self.assertEqual(self.go((b, 6, 1))[0], {a["id"]: "prove"})             # the same day as the miss
        self.assertEqual(self.go((c, 1, 1))[0], {a["id"]: "closed"})

    def test_help_a_guess_or_another_idea_does_not_close_it(self):
        a, b, c = self.pick("quant.algebra.inequalities", 3)
        [other] = self.pick("quant.algebra.quadratics", 1)
        self.assertEqual(self.go((a, 6, 0), (b, 3, 1, {"aided": 1}), (c, 2, 1, {"confidence": "guess"}), (other, 1, 1))[0], {a["id"]: "due"})

    def test_one_right_answer_closes_one_miss_the_oldest_and_a_closed_one_is_not_due(self):
        a, b, c = self.pick("quant.algebra.inequalities", 3)
        states, _, redo = self.go((a, 8, 0), (b, 7, 0), (c, 3, 1))
        self.assertEqual((states, redo), ({a["id"]: "closed", b["id"]: "due"}, 1))
        self.assertEqual(self.go((a, 1, 0, {"first_sight": 0}))[0][a["id"]], "resting")       # missed again: open again

    def test_a_question_dealt_to_prove_one_miss_closes_that_one(self):
        a, b = self.pick("quant.algebra.inequalities", 2)
        self.go((a, 8, 0), (b, 7, 0))
        _, every, _ = self.go((a, 5, 1, {"first_sight": 0}), (b, 5, 1, {"first_sight": 0}))
        [mb] = [m["id"] for m in every["misses"] if m["question_id"] == b["id"]]
        with sets.opened(self.store, NOW) as rec:
            [c] = study.prove(rec, [mb], 1, "r3")["cards"]
        with self.store.transaction() as con:
            new = dict(con.execute("SELECT id, family FROM questions WHERE id = ?", (c["question"]["id"],)).fetchone())
        self.assertEqual(self.go((new, 1, 1))[0], {a["id"]: "prove", b["id"]: "closed"})

    def test_what_waits_in_an_open_set_is_named_and_today_does_not_count(self):
        a, b, c = self.pick("quant.algebra.inequalities", 3)
        _, every, _ = self.go((a, 6, 0), (b, 6, 0), (b, 3, 1, {"first_sight": 0}), (c, 0, 0))
        ids = {m["question_id"]: m["id"] for m in every["misses"]}
        with sets.opened(self.store, NOW) as rec:
            self.assertEqual(study.prove(rec, [ids[c["id"]]], 5, "t1")["cards"], [])                 # missed today
            proof, redo = study.prove(rec, [ids[b["id"]]], 5, "t2")["id"], sets.start(rec, intent="redo", n=1, request="t3")["id"]
            self.assertIn(redo, [s["id"] for s in sets.open_sets(rec)])                              # one card, and still a way back
        _, every, _ = self.go()
        self.assertEqual({m["question_id"]: (m["set"], m["redo"]) for m in every["misses"]}, {a["id"]: (redo, False), b["id"]: (proof, False), c["id"]: (None, False)})

    def test_the_topic_page_reads_the_same_misses(self):
        a, b, c, d = self.pick("quant.algebra.inequalities", 4)
        self.go((a, 9, 0), (b, 8, 0), (b, 5, 1, {"first_sight": 0}), (c, 3, 1), (d, 0, 0))
        with sets.opened(self.store, NOW) as rec:
            got = {q["id"]: (q["state"], q["answer_id"]) for q in ways_run.topic_page(rec, "quant.algebra", {})["questions"]}
            open_ = {m["question_id"]: m["id"] for m in rec.misses.values() if m["state"] != "closed"}
        self.assertEqual({k: got[k][0] for k in (a["id"], b["id"], c["id"], d["id"])}, {a["id"]: "missed", b["id"]: "right", c["id"]: "right", d["id"]: "missed"})     # a is fixed by c: not due any more
        self.assertEqual({k: v[1] for k, v in got.items() if v[1]}, open_)

    def test_a_result_with_no_day_of_its_own_closes_nothing(self):
        [a] = self.pick("quant.algebra.inequalities", 1)
        with self.store.transaction() as con:
            for k, src in (("dated", "{}"), ("total", '{"undated": true}')):
                con.execute("INSERT INTO families(id, exam_id, kind) VALUES (?, 'gre', 'item')", (f"i:{k}",))
                con.execute("INSERT INTO questions(id, exam_id, section, type, subtype, difficulty, origin, source_json, family, hash, playable, created_at) VALUES (?,'gre','quant','quant.algebra','inequalities',2,'logged',?,?,?,0,?)", (k, src, f"i:{k}", k, NOW.isoformat()))
        self.assertEqual(self.go((a, 6, 0), ({"id": "total", "family": "i:total"}, 1, 1))[0], {a["id"]: "due"})
        self.assertEqual(self.go(({"id": "dated", "family": "i:dated"}, 1, 1))[0], {a["id"]: "closed"})

    def test_prove_deals_as_many_as_there_are(self):
        subs = self.pick("quant.algebra.inequalities", 2)
        with self.store.transaction() as con:
            con.execute("INSERT INTO families(id, exam_id, kind) VALUES ('i:site', 'gre', 'item')")
            con.execute("INSERT INTO questions(id, exam_id, section, type, difficulty, origin, source_json, family, hash, playable, created_at) VALUES ('site','gre','quant','quant.algebra',2,'logged','{}','i:site','site',0,?)", (NOW.isoformat(),))
            keep = [r[0] for r in con.execute("SELECT id FROM questions WHERE type = 'quant.algebra' AND subtype = 'inequalities' AND playable = 1 GROUP BY family ORDER BY id LIMIT 3")]
            con.execute(f"UPDATE questions SET retired_at = '2026-01-01' WHERE type = 'quant.algebra' AND playable = 1 AND id NOT IN ({','.join('?' * len(keep))})", keep)
        _, every, _ = self.go(({"id": "site", "family": "i:site"}, 9, 0), (subs[0], 6, 0), (subs[1], 5, 0))
        left = every["new"]["quant.algebra"]
        with sets.opened(self.store, NOW) as rec:
            self.assertEqual(len(study.prove(rec, [m["id"] for m in every["misses"]], 5, "r2")["cards"]), min(3, left))

    def test_prove_deals_new_questions_on_the_same_idea_and_the_record_never_holds_a_key(self):
        a, *_ = self.pick("quant.algebra.inequalities", 1)
        _, every, _ = self.go((a, 6, 0))
        [m] = every["misses"]
        self.assertTrue(m["redo"] and every["new"]["quant.algebra.inequalities"])
        self.assertNotIn("key", str(every))
        with sets.opened(self.store, NOW) as rec:
            got = study.prove(rec, [m["id"]], 5, "r1")
            self.assertEqual(study.prove(rec, [m["id"]], 5, "r1")["id"], got["id"])
            [named] = study.named(rec, [m["id"], "nobody"])
        self.assertEqual([(c["question"]["type"], c["question"]["subtype"], c["met"]) for c in got["cards"]], [("quant.algebra", "inequalities", None)])
        self.assertNotEqual(got["cards"][0]["question"]["id"], a["id"])
        self.assertEqual((named["state"], named["correct"]), ("due", False))


if __name__ == "__main__":
    unittest.main()
