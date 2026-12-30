"""The LSAT map: what a site calls a type lands in the right place, old answers follow a split, and official questions are sorted by it."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

from smudge import importer, moved, sets
from smudge.exams import load_exam
from smudge.official.lsac import LR, RC, kind_of

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_core_reviewed import store_for  # noqa: E402

WAITING = []  # sub-topics with no question. Must stay empty
BANK = Path(__file__).resolve().parents[1] / "src/smudge/data/bank/lsat"


class LsatMap(unittest.TestCase):
    def setUp(self):
        self.pack = load_exam("lsat")

    def test_weights_add_up_to_one_test(self):
        for s in self.pack.sections:
            self.assertEqual(sum(t["test_weight"] for t in self.pack.types if t["section"] == s["id"]), s["scored_questions_per_test"])

    def test_every_sub_topic_has_a_question(self):
        have = Counter((i["type"], i.get("subtype")) for f in BANK.glob("*.json") for i in json.loads(f.read_text(encoding="utf-8"))["items"])
        self.assertEqual([f"{t['id']}.{u['id']}" for t in self.pack.types for u in t.get("subtypes") or [] if not have[t["id"], u["id"]]], WAITING)

    def test_names_that_prep_sites_use(self):
        with sets.opened(store_for(self, "lsat")) as rec:
            for word, want in {"Role": "lr.role", "Argument Part": "lr.role", "Method of Reasoning": "lr.method", "Parallel Reasoning": "lr.parallel", "Parallel Flaw": "lr.parallel_flaw", "MSS": "lr.most_strongly_supported",
                               "Must Be True": "lr.must_be_true", "Must Be False": "lr.must_be_true", "Fill in the Blank": "lr.most_strongly_supported", "PSA": "lr.principle", "RRE": "lr.resolve_paradox", "Meaning in Context": "rc.inference"}.items():
                self.assertEqual(importer.guess_type(rec, word)[0].split(".")[:2], want.split("."), word)

    def test_old_topics_have_a_place(self):
        lines, live = moved.read(self.pack), {t["id"] for t in self.pack.types} | {f"{t['id']}.{u['id']}" for t in self.pack.types for u in t.get("subtypes") or []}
        for old, new in {"lr.method_role.role": "lr.role", "lr.method_role": "lr.method", "lr.parallel.flaw": "lr.parallel_flaw", "lr.must_be_true.facts": "lr.most_strongly_supported", "lr.flaw.shift": "lr.flaw", "rc.inference.effect": "rc.application.new_evidence"}.items():
            self.assertEqual(moved.new_name(lines, live, old), new)

    def test_official_questions_are_sorted_by_their_question_line(self):
        for ask, want in {"Which one of the following most logically completes the argument?": "lr.most_strongly_supported", "The claim about costs plays which one of the following roles in the argument?": "lr.role",
                          "The argument proceeds by": "lr.method", "The flawed pattern of reasoning above is most similar to that in which one of the following?": "lr.parallel_flaw",
                          "Which one of the following is most strongly supported by the information above?": "lr.most_strongly_supported", "Which one of the following, if true, most strongly supports the claim?": "lr.strengthen"}.items():
            self.assertEqual(kind_of(LR, ask, "?"), want, ask)
        for ask, want in {"Which one of the following is most analogous to the change described in the passage?": "rc.application", "The author uses the phrase \"in name only\" to refer to": "rc.inference",
                          "The author would be most likely to agree with which one of the following?": "rc.author_attitude", "Both passages mention which one of the following?": "rc.comparative"}.items():
            self.assertEqual(kind_of(RC, ask, "?"), want, ask)


if __name__ == "__main__":
    unittest.main()
