"""What a new student is offered, and where the choices wait for their own answer."""
import json
import tempfile
import unittest
from pathlib import Path

from smudge.api.exams import rows
from smudge.exams import load_exam, shown
from smudge.sets import predicts
from smudge.store import Store


class Shown(unittest.TestCase):
    def test_the_picker_offers_only_the_shown_exams_until_another_is_begun(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(Path(d))
            self.assertEqual({r["id"] for r in rows(store)}, shown())
            store.set_setting("exam_dates", {"cpa-far": {"test_date": "2027-05-01"}})
            self.assertEqual({r["id"] for r in rows(store)}, shown() | {"cpa-far"})

    def test_only_the_mcat_says_it_is_a_start(self):
        with tempfile.TemporaryDirectory() as d:
            got = {r["id"]: r for r in rows(Store(Path(d)))}
        self.assertEqual([k for k, r in got.items() if r["status"] == "starter"], ["mcat"])

    def test_predicted_topics_are_real(self):
        for e in shown():
            pack = load_exam(e)
            real = {t["id"] for t in pack.types} | {f"{t['id']}.{s['id']}" for t in pack.types for s in t.get("subtypes") or []}
            self.assertLessEqual(predicts(e), real, e)
            self.assertEqual(bool(predicts(e)), e != "sie", e)          # a test of facts has nothing to say first


if __name__ == "__main__":
    unittest.main()
