"""A timed section has the shape of the real one, and never holds part of a passage."""
import json
import tempfile
import unittest
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from smudge import sets, ways_run
from smudge.exams import ExamPackError, _timed, load_exam
from smudge.store import Store

NOW = datetime(2026, 9, 15, 15, tzinfo=timezone.utc)
TIMES = 12


def store_for(case, exam, test_date="2026-11-14"):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    store = Store(Path(tmp.name))
    store.load_packs()
    store.set_profile(exam, test_date=test_date)
    return store


def bank_order(rec):
    out = defaultdict(list)
    for r in rec.con.execute("SELECT passage_id, id FROM questions WHERE exam_id = ? AND playable = 1 AND retired_at IS NULL AND passage_id IS NOT NULL ORDER BY rowid", (rec.pack.id,)):
        out[r[0]].append(r[1])
    return out


def passages(cards):
    """[(passage, its kind, its questions as dealt)], and a passage that comes back later is there twice."""
    out = []
    for c in cards:
        p = c["question"]["passage"]
        if p and (not out or out[-1][0] != p["id"]):
            out.append((p["id"], p["kind"], []))
        if p:
            out[-1][2].append(c["question"]["id"])
    return out


class Shape(unittest.TestCase):
    def setUp(self):
        self.stores = {}

    def deal(self, rec, section, k):
        s = sets.start_section(rec, section=section, factor=1, request=f"{section}{k}")
        if s["id"]:
            sets.close(rec, s["id"])            # never started, so its questions are new again
        return s

    def test_no_timed_section_of_any_exam_holds_part_of_a_passage(self):
        for exam in ("lsat", "gre", "gmat", "sat", "act", "mcat"):
            with sets.opened(store_for(self, exam), NOW) as rec:
                whole = bank_order(rec)
                for sec in rec.pack.sections:
                    for k in range(TIMES):
                        for pid, _, ids in passages(self.deal(rec, sec["id"], k)["cards"]):
                            self.assertEqual(ids, whole[pid], f"{exam} {sec['id']}: whole, once, and in the order it was written")

    def test_an_lsat_reading_section_is_four_passages(self):
        for test_date, total, many, minutes in (("2026-11-14", 27, 4, 35), ("2027-08-07", 40, 6, 52)):
            with sets.opened(store_for(self, "lsat", test_date), NOW) as rec:
                for k in range(TIMES):
                    s = self.deal(rec, "rc", k)
                    ps = passages(s["cards"])
                    self.assertEqual((len(s["cards"]), len(ps), s["section"]["seconds"]), (total, many, minutes * 60))
                    self.assertTrue(all(5 <= len(ids) <= 8 for _, _, ids in ps))
                    self.assertLessEqual(sum(kind == "paired" for _, kind, _ in ps), 1 if many == 4 else 2)

    def test_every_shape_we_can_fill_is_the_real_one(self):
        """Counted from the cards, against numbers written here by hand from the makers' pages (sources.md of each exam)."""
        def lsat_lr(c): return len(c) == 25
        def act_english(c): return sorted(len(i) for _, _, i in passages(c)) == [5, 5, 10, 10, 10, 10]
        def act_reading(c): return [len(i) for _, _, i in passages(c)] == [9] * 4 and sum(k == "paired" for _, k, _ in passages(c)) <= 1
        def gre_quant(c):
            first = [x["question"]["choices"][0]["text"].startswith("Quantity A") if x["question"]["choices"] else False for x in c]
            return first == sorted(first, reverse=True) and sum(first) * 3 == len(c)
        def gre_verbal(c): return abs(sum(bool(x["question"]["passage"]) for x in c) - len(c) / 2) <= 1 and all(len(i) <= 6 for _, _, i in passages(c))
        def sat_rw(c):
            order = ["rw.craft_structure", "rw.information_ideas", "rw.conventions", "rw.expression"]
            at = [order.index(x["question"]["type"]) for x in c]
            return at == sorted(at) and set(at) == {0, 1, 2, 3} and len(c) == 27 and sum(x["question"]["passage"]["kind"] == "paired" for x in c) <= 1
        def sat_math(c):
            level, typed = [x["question"]["difficulty"] for x in c], sum(x["question"]["response"]["kind"] == "number" for x in c)
            return level == sorted(level) and 4 <= typed <= 6 and len(c) == 22 and len({x["question"]["type"] for x in c}) == 4
        for exam, section, ok in (("lsat", "lr", lsat_lr), ("act", "english", act_english), ("act", "reading", act_reading), ("gre", "quant", gre_quant), ("gre", "verbal", gre_verbal),
                                  ("sat", "rw", sat_rw), ("sat", "math", sat_math)):
            with sets.opened(self.stores.get(exam) or self.stores.setdefault(exam, store_for(self, exam)), NOW) as rec:
                for k in range(TIMES):
                    s = self.deal(rec, section, k)
                    self.assertTrue(ok(s["cards"]), f"{exam} {section} {k}")
                    self.assertTrue(s["section"]["real"]["full"])

    def test_a_full_lsat_has_four_sections_a_break_and_one_that_does_not_count(self):
        orders = set()
        with sets.opened(store_for(self, "lsat"), NOW) as rec:
            self.assertEqual((ways_run.test_offer(rec)["sections"], ways_run.test_offer(rec)["short"]), (4, []))
            for k in range(TIMES):
                tid = ways_run.build_test(rec, f"t{k}")["id"]
                t = rec.con.execute("SELECT * FROM tests WHERE id = ?", (tid,)).fetchone()
                out = ways_run.test_out(rec, t)
                self.assertFalse([p for p in out["sections"] if "unscored" in p], "the real one never says which")
                kinds = [p["section"] for p in out["sections"]]
                self.assertIn(sorted(kinds), (["lr", "lr", "lr", "rc"], ["lr", "lr", "rc", "rc"]))
                orders.add(tuple(kinds))
                if k < TIMES - 1:
                    ways_run.drop_test(rec, tid)
            self.assertGreater(len(orders), 2)
            breaks = []
            for p in out["sections"]:
                s = sets.start_section(rec, section=p["section"], factor=1, test_id=tid, test_section=p["id"])
                sets.begin(rec, s["id"])
                sets.finish(rec, s["id"], blind=False)
                r = sets.result(rec, s["id"])
                breaks.append((r["next_part"] or {}).get("break"))
            self.assertEqual(breaks, [0, 10, 0, None])
            self.assertEqual(sum(bool(p.get("unscored")) for p in r["test"]["sections"]), 1)

    def test_an_august_2027_lsat_is_the_new_form(self):
        with sets.opened(store_for(self, "lsat", "2027-08-07"), NOW) as rec:
            offer = ways_run.test_offer(rec)
            self.assertEqual((offer["questions"], offer["minutes"], [(b["after"], b["minutes"]) for b in offer["breaks"]]), (104, 142, [(1, 10), (2, 10)]))
            t = rec.con.execute("SELECT * FROM tests WHERE id = ?", (ways_run.build_test(rec, "t")["id"],)).fetchone()
            self.assertEqual([(p["section"], p["questions"], p["minutes"]) for p in ways_run.test_out(rec, t)["sections"]], [("rc", 40, 52), ("lr", 32, 45), ("lr", 32, 45)])

    def test_the_checker_refuses_a_shape_that_cannot_add_up(self):
        pack = load_exam("lsat")
        exam = json.loads((pack.path / "exam.json").read_text(encoding="utf-8"))
        types = {t["id"] for t in pack.types}
        self.assertEqual(_timed(exam, "lsat", types)["breaks"], [{"after": 2, "minutes": 10}])
        exam["sections"][1]["blocks"][0]["questions"] = 50
        with self.assertRaisesRegex(ExamPackError, "the block has 50"):
            _timed(exam, "lsat", types)

    def test_drills_leave_whole_passages_for_the_clock(self):
        """Ten questions at a time in one topic used to open a new passage for nearly every one, and then no timed reading was left."""
        with sets.opened(store_for(self, "lsat"), NOW) as rec:
            for k in range(3):
                s = sets.start(rec, intent="new", scope="rc.detail", n=4, request=f"d{k}")
                self.assertTrue(s["cards"])
                for c in s["cards"]:
                    sets.shown(rec, s["id"], c["pos"])
                sets.close(rec, s["id"])
            self.assertEqual(len(passages(self.deal(rec, "rc", 0)["cards"])), 4)

    def test_a_small_set_is_not_shut_away_for_the_clock(self):
        """MCAT CARS has a section and a half of passages. Holding a whole section back left 17 of 75 to drill."""
        with sets.opened(store_for(self, "mcat"), NOW) as rec:
            bank = sets.bank_of(rec)
            cars = {q.family for q in bank.questions if q.section == "cars"}
            self.assertLess(len(cars & bank.timed_only), len(cars) / 4)

    def test_a_passage_met_in_part_is_left_out_and_a_short_section_is_whole(self):
        with sets.opened(store_for(self, "lsat"), NOW) as rec:
            whole = bank_order(rec)
            keep = sorted((p for p, ids in whole.items() if 5 <= len(ids) <= 8), key=lambda p: p)[:2]
            for p, ids in whole.items():
                if p not in keep:
                    rec.con.execute("INSERT INTO exposures(family, question_id, passage_id, at, kind) SELECT family, id, passage_id, '2026-09-01T00:00:00+00:00', 'shown' FROM questions WHERE id = ?", (ids[0],))
            s = self.deal(rec, "rc", 0)
            self.assertEqual({p for p, _, _ in passages(s["cards"])}, set(keep))
            n = len(s["cards"])
            self.assertEqual((n, s["section"]["seconds"]), (sum(len(whole[p]) for p in keep), round(35 * 60 * n / 27)))
            self.assertEqual((s["section"]["real"]["full"], s["section"]["real"]["questions"]), (False, 27), "it says it is short, and what the real one has")

    def test_a_reported_question_takes_its_passage_off_the_clock(self):
        with sets.opened(store_for(self, "lsat"), NOW) as rec:
            whole = bank_order(rec)
            for k, ids in enumerate(list(whole.values())[:6]):
                rec.con.execute("INSERT INTO feedback(id, kind, question_id, text, created_at) VALUES (?, 'question', ?, 'wrong', 'x')", (f"f{k}", ids[0]))
            for k in range(TIMES):
                for pid, _, ids in passages(self.deal(rec, "rc", k)["cards"]):
                    self.assertEqual(ids, whole[pid])

    def test_odd_sizes_are_never_called_the_real_shape(self):
        with sets.opened(store_for(self, "act"), NOW) as rec:
            one, two = (r[0] for r in rec.con.execute("SELECT passage_id FROM questions WHERE section = 'science' GROUP BY passage_id ORDER BY passage_id LIMIT 2").fetchall())
            rec.con.execute("UPDATE questions SET passage_id = ? WHERE passage_id = ?", (one, two))      # the bank has no odd sizes left, so join two passages
            rec.con.execute("INSERT INTO exposures(family, question_id, passage_id, at, kind) SELECT family, id, passage_id, '2026-09-01T00:00:00+00:00', 'shown' FROM questions WHERE section = 'science'"
                            " AND passage_id IN (SELECT passage_id FROM questions WHERE section = 'science' GROUP BY passage_id HAVING count(*) <= 7)")
            s = self.deal(rec, "science", 0)
            self.assertTrue(s["cards"])
            self.assertFalse(s["section"]["real"]["full"])

    def test_the_button_says_what_a_timed_set_deals(self):
        with sets.opened(store_for(self, "lsat"), NOW) as rec:
            for scope in ("rc.main_point", "rc.inference", "lr"):
                for n in (5, 10, 20):
                    ask = {"scopes": [scope], "timed": True, "intent": "new", "n": n}
                    said = ways_run.build_count(rec, ask)["deal"]
                    s = ways_run.build(rec, ask | {"request": f"{scope}{n}"}, 1)
                    self.assertEqual(len(s["cards"]), said)
                    sets.close(rec, s["id"])

    def test_a_built_set_on_the_clock_takes_passages_whole(self):
        with sets.opened(store_for(self, "lsat"), NOW) as rec:
            whole = bank_order(rec)
            ask = {"scopes": ["rc.inference"], "timed": True, "intent": "new"}
            n = ways_run.build_count(rec, ask)["n"]
            asked = {r[0] for r in rec.con.execute("SELECT passage_id FROM questions WHERE exam_id = 'lsat' AND type = 'rc.inference'")}
            self.assertEqual(n, sum(len(whole[p]) for p in asked), "a passage with one inference question comes whole")
            for n in (5, 10, 20):
                s = ways_run.build(rec, ask | {"n": n, "request": f"b{n}"}, 1)
                self.assertTrue(s["cards"])
                for pid, _, ids in passages(s["cards"]):
                    self.assertEqual(ids, whole[pid])
                sets.close(rec, s["id"])


if __name__ == "__main__":
    unittest.main()
