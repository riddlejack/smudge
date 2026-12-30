"""Maths templates: both methods agree, every item passes the item checker, letters are balanced, and nothing repeats."""
import os
import re
import sys
import unittest
from collections import Counter
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smudge import items  # noqa: E402
from smudge.exams import load_exam  # noqa: E402
from smudge.quant import available, build, make, templates  # noqa: E402
from smudge.quant.kit import TEMPLATES, Q, _pick  # noqa: E402

SEEDS = int(os.environ.get("QUANT_SEEDS", "60"))  # 160 templates, so 60 is about 9,600 tries


class Templates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # build raises KeyMismatch when the two methods disagree, so reaching the end is itself the main test.
        cls.built = {t.id: [i for i in (build(t, s) for s in range(50_000, 50_000 + SEEDS)) if i] for t in TEMPLATES.values()}

    def test_supply(self):
        want = {("gre", "quant"): 40, ("gmat", "quant"): 30, ("sat", "math"): 40, ("act", "math"): 30, ("gmat", "di"): 8}
        for (exam, section), n in want.items():
            self.assertGreaterEqual(len(templates(exam, section)), n)
        for tid, got in self.built.items():
            self.assertTrue(got, f"{tid} made nothing in {SEEDS} tries")

    def test_every_item_passes_the_checker_and_its_own_key(self):
        for got in self.built.values():
            for i in got:
                self.assertEqual(items.check_item(i, load_exam(i["exam"])), [], i["id"])
                key = i["key"]["value"] if i["response"]["kind"] == "number" else i["key"]
                self.assertTrue(items.grade(i, key)[0], i["id"])

    def test_text_is_clean(self):
        for got in self.built.values():
            for i in got:
                e = i["explanation"]
                text = " \n".join([i["stem"], e["key_step"], e["trap"], e["full"], *e.get("per_choice", {}).values(), *(x["text"] for x in i.get("choices") or [])])
                self.assertNotRegex(text, r"[$=({ ]None\b(?! of)|Fraction\(|\+ -|- -|\blambda\b|\u2014", i["id"])
                self.assertEqual(len(re.findall(r"(?<!\\)\$", text)) % 2, 0, f"{i['id']}: odd number of dollar signs")
                self.assertEqual(text.count("{") - text.count("}"), 0, i["id"])

    def test_every_wrong_choice_has_a_reason(self):
        for got in self.built.values():
            for i in got:
                if i["response"]["kind"] == "one":
                    self.assertEqual(set(i["explanation"]["per_choice"]), {x["id"] for x in i["choices"]} - {i["key"]}, i["id"])

    def test_letters_are_balanced(self):
        for exam, n in (("gre", 5), ("gmat", 5), ("sat", 4), ("act", 4)):
            c = Counter(i["key"] for t in templates(exam) for i in self.built[t.id] if len(i.get("choices") or []) == n and isinstance(i["key"], str) and "data_sufficiency" not in i["type"])
            for letter in "ABCDE"[:n]:
                self.assertTrue(0.6 / n < c[letter] / c.total() < 1.4 / n, f"{exam} {dict(c)}")

    def test_same_seed_same_item(self):
        for t in list(TEMPLATES.values())[::7]:
            self.assertEqual(build(t, 50_001), build(t, 50_001))

    def test_a_disagreement_is_refused(self):
        self.assertIsNone(_pick(Random(1), Q("s", 5, 5, "k", "t", "f", wrong=[(5, "same"), (6, "one")]), 5))


class Make(unittest.TestCase):
    def test_new_ideas_only_and_never_topped_up(self):
        first = make("gre", "quant.algebra", 100, rng=Random(1), avoid=set())
        self.assertEqual(len(first), 100)
        fams = {i["family"] for i in first}
        self.assertEqual(len(fams), available("gre", "quant.algebra"))
        self.assertEqual(make("gre", "quant.algebra", 5, avoid=fams), [])
        met = {i["family"] for i in first[:4]}
        got = make("gre", "quant.algebra", 5, avoid=met, rng=Random(2))
        self.assertEqual(len({i["family"] for i in got}), 5)
        self.assertFalse({i["family"] for i in got} & met)

    def test_one_like_this_never_repeats_a_variant(self):
        seed = make("sat", "math", 1, rng=Random(3))[0]
        met, shown = {seed["family"], seed["id"]}, {seed["id"]}
        for k in range(12):
            got = make("sat", "", 1, avoid=met, like=seed, rng=Random(k))
            self.assertEqual(got[0]["family"], seed["family"])
            self.assertNotIn(got[0]["id"], shown)
            shown.add(got[0]["id"])
            met.add(got[0]["id"])

    def test_like_a_question_we_did_not_write(self):
        got = make("act", "", 1, like={"id": "x", "family": "h:abc", "type": "math.geometry", "subtype": "trig", "difficulty": 3})
        self.assertEqual((got[0]["type"], got[0]["subtype"], got[0]["source"]["origin"]), ("math.geometry", "trig", "generated"))

    def test_unknown_topic_is_an_error(self):
        with self.assertRaises(ValueError):
            make("gre", "quant.nope", 1)


if __name__ == "__main__":
    unittest.main()
