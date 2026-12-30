"""The MCAT map: the AAMC's own shares and category names, questions under every category, and lessons and cards where the app says there are some."""
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from smudge.exams import load_exam

DATA = Path(__file__).resolve().parents[1] / "src/smudge/data"
WAITING = ("bio.",)  # Biology and biochemistry: no lessons or cards yet, and `missing` says so. This must end up empty


class McatMap(unittest.TestCase):
    def setUp(self):
        self.pack = load_exam("mcat")
        self.items = [i for f in (DATA / "bank/mcat").glob("*.json") for i in json.loads(f.read_text(encoding="utf-8"))["items"]]
        self.study = json.loads((DATA / "exams/mcat/study.json").read_text(encoding="utf-8"))
        self.leaves = [f"{t['id']}.{u['id']}" for t in self.pack.types for u in t.get("subtypes") or []]

    def test_shares_are_the_published_ones(self):
        share = {t["id"].split(".")[-1]: t["test_weight"] for t in self.pack.types}
        total = Counter()
        for t in self.pack.types:
            total[t["section"]] += t["test_weight"]
        for t in self.pack.types:
            share[t["id"]] = round(100 * t["test_weight"] / total[t["section"]])
        for topic, want in {"chem.fc4": 40, "chem.fc5": 60, "bio.fc1": 55, "bio.fc2": 20, "bio.fc3": 25, "psych.fc6": 25, "psych.fc7": 35, "psych.fc8": 20, "psych.fc9": 15, "psych.fc10": 5, "cars.comprehension": 30, "cars.within": 30, "cars.beyond": 40}.items():
            self.assertAlmostEqual(share[topic], want, delta=1, msg=topic)

    def test_the_aamc_has_31_science_categories(self):
        science = [x.rsplit(".", 1)[1] for x in self.leaves if not x.startswith("cars.")]
        self.assertEqual(len(science), 31)
        self.assertTrue(all(re.fullmatch(r"(10|[1-9])[a-e]", x) for x in science), science)

    def test_every_category_has_a_question(self):
        have = {f"{i['type']}.{i.get('subtype')}" for i in self.items}
        self.assertEqual([x for x in self.leaves if x not in have], [])

    def test_every_category_has_a_lesson_and_cards(self):
        lessons = [x["scope"] for x in self.study["lessons"]]
        cards = {x["scope"] for x in self.study["cards"]}
        for leaf in self.leaves:
            self.assertTrue(any(leaf == s or leaf.startswith(s + ".") for s in lessons), f"no lesson for {leaf}")
            if not leaf.startswith("cars"):                         # CARS has no facts to learn
                self.assertIn(leaf, cards)



if __name__ == "__main__":
    unittest.main()
