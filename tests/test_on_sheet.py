"""A missed answer as the answer sheet on Review shows it, for every kind of question."""
import json
import unittest

from smudge.study import _on_sheet


def row(kind, choices, given, key, **more):
    return {"response_json": json.dumps({"kind": kind} | more), "choices_json": json.dumps([{"id": c} for c in choices]), "given_json": json.dumps(given), "key_json": json.dumps(key)}


class OnSheet(unittest.TestCase):
    def test_letters_for_what_has_letters_and_words_for_the_rest(self):
        slots = [{"id": "i", "choices": [{"id": "A"}, {"id": "B"}, {"id": "C"}]}, {"id": "ii", "choices": [{"id": "D"}, {"id": "E"}, {"id": "F"}]}]
        self.assertEqual(_on_sheet(row("one", "ABCDE", "C", "A"), False), {"letters": list("ABCDE"), "given": ["C"], "answer": ["A"], "said": None})
        self.assertEqual(_on_sheet(row("many", "ABC", ["A"], ["A", "C"]), False)["answer"], ["A", "C"])
        self.assertEqual(_on_sheet(row("blanks", "", {"i": "B", "ii": "D"}, {"i": "B", "ii": "F"}, slots=slots), False), {"letters": list("ABCDEF"), "given": ["B", "D"], "answer": ["B", "F"], "said": None})
        self.assertEqual(_on_sheet(row("number", "", "1", {"value": "23"}), False)["said"], "You 1, answer 23")

    def test_a_redo_gives_nothing_away(self):
        for r in (row("one", "ABCDE", "C", "A"), row("number", "", "1", {"value": "23"})):
            x = _on_sheet(r, True)
            self.assertEqual((x["given"], x["answer"]), ([], []))
            self.assertNotIn("23", str(x["said"]))


if __name__ == "__main__":
    unittest.main()
