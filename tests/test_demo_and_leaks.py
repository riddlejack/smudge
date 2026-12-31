import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import plan, sets
from smudge.demo import sample_store, seed_demo_store
from smudge.store import Store

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestDemoAndPrivacyGate(unittest.TestCase):
    def test_every_exam_has_a_sample_student(self):
        for exam_id in ("lsat", "gre", "gmat", "sat", "act"):
            with tempfile.TemporaryDirectory() as tmp:
                store = Store(Path(tmp), db_name=f"{exam_id}.db")
                seed_demo_store(store, exam_id=exam_id)
                with sets.opened(store) as rec:
                    p, day = rec.progress(), plan.today(rec)
                self.assertGreaterEqual(p["answered"], 200)
                self.assertIsNotNone(p["misses_a_test"])
                self.assertGreater(p["topics"][0]["misses_a_test"]["mid"], 0)
                self.assertEqual(len(p["scores"]), 2)
                self.assertTrue(day["main"]["title"])

    def test_a_sample_student_can_be_made_on_any_day(self):
        # A typed-in answer has no choices to pick a wrong one from. December 31, 2026: the SAT and GRE students failed on about half of all days.
        for exam_id, days in (("sat", range(1, 5)), ("gre", (5, 8, 10))):
            for d in days:
                with self.subTest(exam=exam_id, day=d), tempfile.TemporaryDirectory() as tmp:
                    seed_demo_store(Store(Path(tmp), db_name=f"{exam_id}.db"), exam_id=exam_id, reference_now=datetime(2026, 12, 30, 23, 55, tzinfo=timezone.utc) + timedelta(days=d))

    def test_the_sample_student_gets_questions_that_came_later_the_same_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            own = Store(Path(tmp))
            first = sample_store(own, "gre").db_path
            self.assertEqual(sample_store(own, "gre").db_path, first)
            with own.transaction() as con:
                con.execute("INSERT INTO packs VALUES ('later', 'gre', 'changed', 1, '2026-12-22')")
            self.assertNotEqual(sample_store(own, "gre").db_path, first)
            self.assertFalse(first.exists())

    def leaks(self, root):
        spec = importlib.util.spec_from_file_location("check_leaks", REPO_ROOT / "scripts" / "check_leaks.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.scan_repo(root)

    def test_repo_passes_privacy_leak_check(self):
        issues = self.leaks(REPO_ROOT)
        self.assertEqual(issues, [], f"Leak check found issues: {issues}")

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_leak_check_reads_what_git_would_take_and_nothing_else(self):
        home = "/Us" + "ers/someone/notes"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", tmp], check=True)
            (root / ".gitignore").write_text(".venv/\n", encoding="utf-8")
            (root / ".venv").mkdir()
            (root / ".venv" / "pyvenv.cfg").write_text(home, encoding="utf-8")
            self.assertEqual(self.leaks(root), [])                               # a developer's own environment is not in the repo
            (root / "new.md").write_text(home, encoding="utf-8")                 # not added yet, but it could be
            (root / "data").mkdir()
            (root / "data" / "notes.txt").write_text("x", encoding="utf-8")
            found = " ".join(self.leaks(root))
            self.assertIn("new.md", found)
            self.assertIn("Forbidden directory in repo: data", found)


if __name__ == "__main__":
    unittest.main()
