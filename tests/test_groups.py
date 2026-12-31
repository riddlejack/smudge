"""Headings on the practice page name each topic and kind once, and only ones that exist."""
import json
import unittest
from pathlib import Path

EXAMS = Path(__file__).parents[1] / "src/smudge/data/exams"


class Groups(unittest.TestCase):
    def test_every_scope_is_real_and_named_once(self):
        for f in EXAMS.glob("*/groups.json"):
            for of, groups in json.loads(f.read_text(encoding="utf-8")).items():
                got = [s for g in groups for s in g["scopes"]]
                self.assertEqual(len(got), len(set(got)), of)
                section, _, kind = of.partition(".")
                rows = json.loads((f.parent / f"subtypes.{section}.json").read_text(encoding="utf-8")) if kind else json.loads((f.parent / "types.json").read_text(encoding="utf-8"))
                text = json.dumps(rows)
                for s in got:
                    self.assertTrue(f'"{s}"' in text or f'"{s.rsplit(".", 1)[1]}"' in text, s)


if __name__ == "__main__":
    unittest.main()
