"""Random students against a made-up bank: no surprise repeat, ever, and the number on a button is the number dealt."""
import os
import random
import tempfile
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import sets
from smudge.api.http import ApiError
from smudge.exams import load_exam
from smudge.store import Store

RUNS = int(os.environ.get("DEAL_RUNS", 10))         # each is 100 sessions
GRE = load_exam("gre")


def fill(store, rnd, n=300, exam="gre"):
    """n made-up questions: templates with many variants, twins under two ids, passages, and a saved test."""
    pack = load_exam(exam)
    items = []
    with store.transaction() as con:
        for p in range(8):
            store.put_passage(con, {"id": f"p{p}", "exam": exam, "body": f"Made-up passage {p}.", "source": {"name": "T", "origin": "original"}})
        for k in range(n):
            t = rnd.choice(pack.types)
            stem = rnd.choice(items)["stem"] if items and rnd.random() < .08 else f"Made-up question number {k}, asked plainly?"
            twin = next((i for i in items if i["stem"] == stem), None)
            it = {"id": f"q{k:04}", "exam": exam, "section": (twin or t)["section"], "type": twin["type"] if twin else t["id"], "difficulty": rnd.randint(1, 4), "response": {"kind": "one"},
                  "stem": stem, "choices": [{"id": c, "text": f"choice {c}"} for c in "ABCD"], "key": "B", "explanation": {"key_step": "k", "full": "f"},
                  "source": {"name": "T", "licence": "x", "origin": "original"}, "key_origin": {"method": "computed", "detail": "d"}}
            if it["section"] == "quant" and k % 2:                      # the GRE's own comparisons: its sections open with these
                it["choices"][0]["text"] = "Quantity A is greater."
            elif it["section"] == "quant" and k % 6 == 0:
                it |= {"response": {"kind": "many"}, "key": ["B"]}
            if not twin and rnd.random() < .3:
                it["family"] = f"t:{it['type']}-{rnd.randrange(5)}"
            elif not twin and it["type"] == "verbal.rc":
                it["passage"] = f"p{k % 8}"
            items.append(it)
            store.put_item(con, it, test_id="saved" if rnd.random() < .1 else None)
        con.execute("INSERT INTO tests VALUES ('saved', ?, 'Saved', NULL, '[{\"id\":\"s\",\"section\":\"quant\",\"name\":\"S\",\"minutes\":10,\"question_ids\":[]}]', NULL, 1, '2026-01-01')", (exam,))
    return items


class Dealer(unittest.TestCase):
    def make(self, seed=0, n=300):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(Path(tmp.name))
        store.set_profile("gre")
        fill(store, random.Random(seed), n)
        return store

    def test_no_surprise_repeat(self):
        c = Counter()
        for seed in range(RUNS):
            self.live(seed, c)
        self.assertGreater(c["new"], RUNS * 20)
        self.assertGreater(c["repeats, labelled"], 0)
        self.assertGreater(c["short"], 0)

    def live(self, seed, c):
        rnd, store, t = random.Random(seed), self.make(seed), datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
        scopes = [None, "quant", "verbal", *[x["id"] for x in GRE.types]]
        met, fam = set(), {}
        with store.connect() as con:
            fam = dict(con.execute("SELECT id, family FROM questions"))
        for k in range(100):
            t += timedelta(minutes=rnd.choice([1, 20, 600, 3000]))
            scope, intent, n = rnd.choice(scopes), rnd.choice(["new"] * 6 + ["redo", "again", "variant", "first"]), rnd.choice([1, 5, 10])
            with sets.opened(store, t) as rec:
                count = sets.bank_of(rec).count(scope, intent)
                timed = rnd.random() < .1
                s = sets.start_section(rec, section=rnd.choice(["quant", "verbal"]), factor=1, request=f"r{k}") if timed else sets.start(rec, intent=intent, scope=scope, n=n, request=f"r{k}")
                if s["id"]:
                    self.assertEqual(sets.start(rec, intent="new", request=f"r{k}")["id"], s["id"], "a double tap dealt twice")
                fams = [fam[x["question"]["id"]] for x in s["cards"]]
                self.assertEqual(len(fams), len(set(fams)), "the same question twice in one set")
                if not timed and intent != "first":
                    self.assertEqual(len(fams), min(n, count), "the button lied")
                for x, f in zip(s["cards"], fams):
                    fresh = timed or intent in ("new", "first")
                    self.assertEqual(f in met, not fresh, "a repeat in a New set" if fresh else "a new one in a Redo")
                    self.assertEqual(bool(x["met"]), f in met, "a repeat with nothing saying so")
                    c["repeats, labelled"] += f in met
                    if f in met and intent == "variant":
                        self.assertNotIn(x["question"]["id"], self.ids(rec))
                if len(fams) < (1 if timed or intent == "first" else n):
                    c["short"] += 1
                    bank = sets.bank_of(rec)
                    bank.held |= set(fams)
                    self.assertTrue(s["next"] or not any(bank.count(None, i, kept=False) for i in ("new", "again", "redo")), "ran out with nothing to offer")
                if not s["id"]:
                    continue
                if timed:
                    sets.begin(rec, s["id"])
                    self.assertEqual({(x["correct"], x["reveal"]) for x in sets.view(rec, s["id"])["cards"]}, {(None, None)})
                c["new"] += intent == "new"
                stop = rnd.choice([len(fams), rnd.randint(0, len(fams))])
                for pos in range(min(stop + 1, len(fams))):
                    sets.shown(rec, s["id"], pos)
                    if pos < stop:
                        sets.answer(rec, s["id"], pos=pos, given=rnd.choice("AB"), seconds=30, request=f"r{k}-{pos}")
                    met.add(fams[pos])
                if timed:
                    sets.finish(rec, s["id"], blind=False)
                elif rnd.random() < .7:
                    sets.close(rec, s["id"])

    def ids(self, rec):
        return {r[0] for r in rec.con.execute("SELECT question_id FROM exposures")}

    def test_every_new_question_comes_once_in_exactly_enough_sets(self):
        store = self.make(3, 200)
        with sets.opened(store) as rec:
            whole, got, taps = sets.bank_of(rec).count("quant.algebra"), [], 0
            while (s := sets.start(rec, intent="new", scope="quant.algebra", n=5))["id"]:
                taps += 1
                got += [x["question"]["id"] for x in s["cards"]]
                self.assertLess(taps, 99)
            self.assertEqual((len(got), len(set(got)), taps), (whole, whole, -(-whole // 5)))

    def test_topic_numbers_are_what_a_set_deals(self):
        store = self.make(4)
        with sets.opened(store) as rec:
            bank = sets.bank_of(rec)
            for scope, k in bank.counts().items():
                self.assertEqual(k["new"], bank.count(scope), scope)
                self.assertEqual(len(bank.pool(scope, "new")), k["new"])

    def test_a_miss_rests_then_comes_back_without_its_answer(self):
        store, t = self.make(5), datetime(2026, 3, 1, tzinfo=timezone.utc)
        with sets.opened(store, t) as rec:
            s = sets.start(rec, intent="new", scope="quant", n=3)
            q = s["cards"][0]["question"]["id"]
            self.assertFalse(sets.answer(rec, s["id"], pos=0, given="A")["correct"])
            again = sets.answer(rec, s["id"], pos=0, given="B")
            self.assertFalse(again["correct"], "an untimed answer is final")
        with sets.opened(store, t + timedelta(days=1)) as rec:
            self.assertEqual(sets.bank_of(rec).count(None, "redo"), 0)
        with sets.opened(store, t + timedelta(days=3)) as rec:
            card = sets.start(rec, intent="redo", n=5)["cards"][0]
            self.assertEqual((card["question"]["id"], card["met"]["correct"], card["given"], card["reveal"]), (q, False, None, None))

    def test_a_timed_section_keeps_its_secrets_until_it_is_done(self):
        store, t = self.make(6), datetime(2026, 3, 1, 9, tzinfo=timezone.utc)
        with sets.opened(store, t) as rec:
            s = sets.start_section(rec, section="quant", factor=1.5, request="x")
            sid = s["id"]
            self.assertEqual((len(s["cards"]), s["section"]["seconds"], s["section"]["state"]), (12, 21 * 90, "ready"))
            sets.begin(rec, sid)
            for pos in range(10):
                out = sets.answer(rec, sid, pos=pos, given="A", seconds=60)
                self.assertEqual((out["correct"], out["reveal"]), (None, None))
            sets.answer(rec, sid, pos=0, given="B", seconds=70)                 # changed his mind
            with self.assertRaises(ApiError):
                sets.give_up(rec, sid, 1)
        self.assertTrue(sets.tutor_off.__doc__)
        with sets.opened(store, t + timedelta(minutes=40)) as rec:              # time ran out while nobody was looking
            v = sets.view(rec, sid)
            self.assertEqual((v["section"]["state"], {c["correct"] for c in v["cards"]}, {c["reveal"] for c in v["cards"]}), ("blind", {None}, {None}))
            self.assertEqual(rec.con.execute("SELECT count(*) FROM answers").fetchone()[0], 0, "nothing is written that Review could show")
            with self.assertRaises(ApiError):
                sets.result(rec, sid)
            sets.answer(rec, sid, pos=1, given="B")
            v = sets.finish(rec, sid, blind=False)
            self.assertEqual((v["cards"][1]["given"], v["cards"][1]["blind_given"], v["cards"][1]["correct"], v["cards"][11]["given"]), ("A", "B", False, None))
            self.assertNotIn("blind_given", v["cards"][0])      # left out until they give one, so the first answer still shows
            self.assertTrue(v["cards"][1]["answer_id"])
            r = sets.result(rec, sid)
            self.assertEqual((r["right"], r["timed"]["blind_right"], r["answered"], r["total"]), (1, 2, 10, 12))
            self.assertEqual(r["timed"]["used"], r["timed"]["allowed"], "the clock ran out, so all of it was used, whatever the answers add up to")
            self.assertEqual(len(rec.rows), 10)
            rec.con.execute("UPDATE sets SET exam_id = 'lsat' WHERE id = ?", (sid,))
            with self.assertRaisesRegex(ApiError, "from the LSAT"):      # an old link after switching tests
                sets.result(rec, sid)

    def test_a_reported_question_is_not_dealt_again(self):
        store = self.make(7)
        with sets.opened(store) as rec:
            q = sets.bank_of(rec).pool("quant", "new")[0]
            rec.con.execute("INSERT INTO feedback(id, kind, question_id, text, created_at) VALUES ('f', 'question', ?, 'wrong', 'x')", (q.id,))
            self.assertNotIn(q.id, [x.id for x in sets.bank_of(rec).questions])


if __name__ == "__main__":
    unittest.main()
