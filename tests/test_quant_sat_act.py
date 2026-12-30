"""SAT and ACT maths: enough ideas in every part of the map, and the shape each test uses."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from smudge.bank import BANK_DIR  # noqa: E402
from smudge.exams import load_exam  # noqa: E402
from smudge.quant import templates  # noqa: E402

IDEAS_IN_A_SUBTOPIC, IDEAS_IN_A_TOPIC, VARIANTS = 4, 9, 3


def shipped(exam):
    return [i for f in sorted((BANK_DIR / exam).glob("quant-*.json")) for i in json.loads(f.read_text(encoding="utf-8"))["items"]]


class Coverage(unittest.TestCase):
    def test_every_part_of_the_map_has_enough_ideas(self):
        for exam in ("sat", "act"):
            subs = {}
            for i in shipped(exam):
                subs.setdefault((i["type"], i["subtype"]), set()).add(i["family"])
            for t in load_exam(exam).types:
                if not t["id"].startswith("math."):
                    continue
                self.assertGreaterEqual(sum(len(v) for k, v in subs.items() if k[0] == t["id"]), IDEAS_IN_A_TOPIC, f"{exam} {t['id']}")
                for s in t["subtypes"]:
                    self.assertGreaterEqual(len(subs.get((t["id"], s["id"]), ())), IDEAS_IN_A_SUBTOPIC, f"{exam} {t['id']}.{s['id']}")

    def test_every_idea_ships_three_variants_under_its_own_topic(self):
        for exam in ("sat", "act"):
            items = shipped(exam)
            self.assertEqual(len({i["id"] for i in items}), len(items))
            got = Counter((i["family"], i["type"], i["subtype"]) for i in items)
            self.assertEqual(got, {(t.family, t.type, t.subtype): VARIANTS for t in templates(exam, "math")})

    def test_answer_forms_match_the_tests(self):
        """About a quarter of SAT maths answers are typed. Every ACT maths question has four choices."""
        self.assertEqual({(i["response"]["kind"], len(i["choices"])) for i in shipped("act")}, {("one", 4)})
        sat = shipped("sat")
        typed = sum(i["response"]["kind"] == "number" for i in sat) / len(sat)
        self.assertTrue(0.2 <= typed <= 0.33, typed)
        self.assertEqual({len(i["choices"]) for i in sat if i["response"]["kind"] == "one"}, {4})

    def test_every_level_is_there(self):
        for exam in ("sat", "act"):
            c = Counter(t.difficulty for t in templates(exam, "math"))
            self.assertTrue(all(c[k] >= 9 for k in (1, 2, 3, 4)), (exam, c))


if __name__ == "__main__":
    unittest.main()
