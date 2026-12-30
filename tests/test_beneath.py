"""Going back a step in maths, and where a short check says to start."""
import unittest
from types import SimpleNamespace

from smudge import beneath
from smudge.exams import load_exam, shown
from smudge.placement import estimate

P, R, F, LE = "quant.arithmetic.percents", "quant.arithmetic.ratios", "quant.arithmetic.fractions", "quant.word_problems.profit"


class Rec:
    def __init__(self, tries, slips=()):
        self.pack, self.names, self.stakes = SimpleNamespace(id="gre"), str, {}
        self.dated = [{"qtype": s.rpartition(".")[0], "subtype": s.rpartition(".")[2], "first_sight": 1, "aided": 0, "id": f"a{k}", "answered_at": k, "correct": ok, "difficulty": d} for k, (s, ok, d) in enumerate(tries)]
        self.con = SimpleNamespace(execute=lambda *_: [(x,) for x in slips])


def runs(s, marks, level=2):
    return [(s, m == "1", level) for m in marks]


class Beneath(unittest.TestCase):
    def at(self, *tries, **k):
        got = beneath.offer(Rec([x for t in tries for x in t], **k))
        return got and (got["over"], got["scope"])

    def test_a_slip_or_two_sends_nobody_back(self):
        for marks in ("0", "00", "11011", "10101", "00111"):
            self.assertIsNone(self.at(runs(P, marks)), marks)

    def test_three_of_the_last_five_offers_the_topic_underneath(self):
        self.assertEqual(self.at(runs(P, "10010")), (P, R))
        self.assertIsNone(self.at(runs(P, "00011111")))                         # old misses, right since

    def test_slips_they_named_and_the_hardest_questions_do_not_count(self):
        self.assertIsNone(self.at(runs(P, "10010"), slips=("a1",)))
        self.assertIsNone(self.at(runs(P, "0000", level=4)))

    def test_not_to_a_topic_that_is_already_solid_and_further_down_when_it_is_shaky_too(self):
        self.assertIsNone(self.at(runs(P, "000"), runs(R, "11110")))
        self.assertEqual(self.at(runs(LE, "000"), runs(P, "000"))[1], R)
        self.assertEqual(self.at(runs(P, "000"), runs(R, "000"))[1], F)

    def test_every_link_is_real_and_has_no_loop(self):
        for e in shown():
            pack, links = load_exam(e), beneath.rests(e)
            real = {f"{t['id']}.{s['id']}" for t in pack.types for s in t.get("subtypes") or []}
            for s, on in links.items():
                self.assertTrue({s, *(x["on"] for x in on)} <= real, (e, s))
                seen, todo = set(), [s]
                while todo:
                    for x in links.get(todo.pop(), []):
                        self.assertNotEqual(x["on"], s)
                        if x["on"] not in seen:
                            seen.add(x["on"])
                            todo.append(x["on"])
        self.assertEqual({e for e in shown() if beneath.rests(e)}, {"gre", "gmat", "sat"})


class Level(unittest.TestCase):
    def test_a_check_moves_the_start_but_not_to_the_ends(self):
        low, high = (estimate([(d, ok) for d in (2, 3, 2, 4, 3)]) for ok in (False, True))
        self.assertTrue(1 < low < 2 < 2.5 < high < 4, (low, high))


if __name__ == "__main__":
    unittest.main()
