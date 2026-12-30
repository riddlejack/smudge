"""moved.json: a topic is renamed, split or merged, and what the student did there goes with it."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from smudge import moved
from smudge.exams import BUILTIN_EXAMS_DIR, ExamPackError, list_exams, load_exam, validate_exam_dir
from smudge.record import Record
from smudge.store import Store
from tests.test_core_contract import item

# quant.old was split: its sub-topics went to two places, and anything without one lands in algebra. quant.gone was only renamed.
LINES = {"quant.old": "quant.algebra", "quant.old.lines": "quant.algebra", "quant.old.percent": "quant.arithmetic.percents", "quant.gone": "quant.data_analysis", "verbal.old": "quant.geometry"}


class Moved(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "gre"
        shutil.copytree(BUILTIN_EXAMS_DIR / "gre", self.dir)
        (self.dir / "moved.json").unlink(missing_ok=True)
        self.store = Store(Path(tmp.name) / "home")

    def pack(self, lines=LINES):
        (self.dir / "moved.json").write_text(lines if isinstance(lines, str) else json.dumps(lines))
        return validate_exam_dir(self.dir)

    def old(self, con, id_, type_, sub=None, exam="gre", section="quant"):
        self.store.put_item(con, item(id=id_, stem=f"Question {id_}?", source={"name": "Site", "licence": "", "origin": "logged"}))
        con.execute("UPDATE questions SET exam_id = ?, section = ?, type = ?, subtype = ? WHERE id = ?", (exam, section, type_, sub, id_))

    def place(self, con, id_):
        return tuple(con.execute("SELECT section, type, subtype FROM questions WHERE id = ?", (id_,)).fetchone())

    def test_everything_that_names_a_topic_follows(self):
        pack = self.pack()
        with self.store.transaction() as con:
            for id_, type_, sub in (("q-split-bare", "quant.old", None), ("q-lines", "quant.old", "lines"), ("q-percent", "quant.old", "percent"), ("q-unlisted", "quant.old", "other"),
                                    ("q-renamed", "quant.gone", None), ("q-live", "quant.algebra", "inequalities")):
                self.old(con, id_, type_, sub)
            self.old(con, "q-verbal", "verbal.old", section="verbal")
            self.old(con, "q-other-exam", "quant.old", exam="gmat")
            con.execute("INSERT INTO sets(id, exam_id, title, scope, intent, asked, opened_at) VALUES ('s1','gre','Old','quant.old.percent','new',5,'2026-01-01'), ('s2','gre','All','quant','new',5,'2026-01-01')")
            con.execute("INSERT INTO study_tries(exam_id, kind, item, scope, at) VALUES ('gre','spot','x','quant.gone','2026-01-01')")
            con.execute("INSERT INTO settings VALUES ('import_words:gre', ?)", (json.dumps({"percents": "quant.old.percent", "lines": "quant.algebra"}),))
            con.execute("INSERT INTO notes(id, text, topic, created_at) VALUES ('n1','a','quant.gone','2026-01-01')")
            con.execute("INSERT INTO notes(id, text, topic, question_id, created_at) VALUES ('n2','b','quant.old','q-other-exam','2026-01-01')")
            con.execute("INSERT INTO imports(id, source, file_hash, mapping_json, created_at) VALUES ('i1','Site','h',?,'2026-01-01')",
                        (json.dumps({"columns": {"type": "Topic"}, "values": {"type": {"Percents": "quant.old.percent", "Lines": "quant.algebra"}, "correct": {"Y": True}}}),))
            before = [r[0] for r in con.execute("SELECT id FROM questions ORDER BY id")]
            self.assertEqual(moved.apply(con, pack), 11)
            self.assertEqual(before, [r[0] for r in con.execute("SELECT id FROM questions ORDER BY id")])
            self.assertEqual(self.place(con, "q-split-bare"), ("quant", "quant.algebra", None))
            self.assertEqual(self.place(con, "q-lines"), ("quant", "quant.algebra", None))
            self.assertEqual(self.place(con, "q-percent"), ("quant", "quant.arithmetic", "percents"))
            self.assertEqual(self.place(con, "q-unlisted"), ("quant", "quant.algebra", None))
            self.assertEqual(self.place(con, "q-renamed"), ("quant", "quant.data_analysis", None))
            self.assertEqual(self.place(con, "q-verbal"), ("quant", "quant.geometry", None))
            self.assertEqual(self.place(con, "q-live"), ("quant", "quant.algebra", "inequalities"))
            self.assertEqual(self.place(con, "q-other-exam")[1], "quant.old")
            self.assertEqual([r[0] for r in con.execute("SELECT scope FROM sets ORDER BY id")], ["quant.arithmetic.percents", "quant"])
            self.assertEqual(con.execute("SELECT scope FROM study_tries").fetchone()[0], "quant.data_analysis")
            self.assertEqual(json.loads(con.execute("SELECT value_json FROM settings WHERE key = 'import_words:gre'").fetchone()[0]), {"percents": "quant.arithmetic.percents", "lines": "quant.algebra"})
            self.assertEqual([r[0] for r in con.execute("SELECT topic FROM notes ORDER BY id")], ["quant.data_analysis", "quant.old"])
            m = json.loads(con.execute("SELECT mapping_json FROM imports").fetchone()[0])
            self.assertEqual(m, {"columns": {"type": "Topic"}, "values": {"type": {"Percents": "quant.arithmetic.percents", "Lines": "quant.algebra"}, "correct": {"Y": True}}})
            self.assertEqual(moved.apply(con, pack), 0)                      # twice is the same as once

    def test_a_sub_topic_can_land_on_a_bare_topic(self):
        for target in ("quant.algebra", "quant.geometry"):                      # its own topic, or another
            with self.subTest(target=target), self.store.transaction() as con:
                pack = self.pack({"quant.algebra.split": target})
                for t in ("answers", "questions", "sets", "study_tries", "settings", "notes"):
                    con.execute(f"DELETE FROM {t}")
                self.old(con, "q-1", "quant.algebra", "split")
                self.old(con, "q-2", "quant.algebra", "inequalities")
                con.execute("INSERT INTO sets(id, exam_id, title, scope, intent, asked, opened_at) VALUES ('s1','gre','Old','quant.algebra.split','new',5,'2026-01-01')")
                con.execute("INSERT INTO study_tries(exam_id, kind, item, scope, at) VALUES ('gre','spot','x','quant.algebra.split','2026-01-01')")
                con.execute("INSERT INTO settings VALUES ('import_words:gre', ?)", (json.dumps({"split": "quant.algebra.split"}),))
                con.execute("INSERT INTO notes(id, text, topic, created_at) VALUES ('n1','a','quant.algebra.split','2026-01-01')")
                self.assertEqual(moved.apply(con, pack), 5)
                self.assertEqual(self.place(con, "q-1"), ("quant", target, None))
                self.assertEqual(self.place(con, "q-2"), ("quant", "quant.algebra", "inequalities"))
                for ask in ("SELECT scope FROM sets", "SELECT scope FROM study_tries", "SELECT topic FROM notes"):
                    self.assertEqual([r[0] for r in con.execute(ask)], [target])
                self.assertEqual(json.loads(con.execute("SELECT value_json FROM settings").fetchone()[0]), {"split": target})
                self.assertEqual(moved.apply(con, pack), 0)

    def test_a_topic_another_exam_still_uses_is_left_where_the_exam_is_not_known(self):
        t = load_exam("gmat").types[0]["id"]
        self.assertNotIn(t, load_exam("gre").type_by_id)
        pack = self.pack({t: "quant.algebra"})
        with self.store.transaction() as con:
            con.execute("INSERT INTO notes(id, text, topic, created_at) VALUES ('n1','a',?,'2026-01-01')", (t,))
            self.assertEqual(moved.apply(con, pack), 0)

    def test_answers_are_counted_in_the_new_place_and_none_is_added(self):
        with self.store.transaction() as con:
            self.old(con, "q-1", "quant.old", "percent")
            fam = con.execute("SELECT family FROM questions").fetchone()[0]
            con.execute("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, correct, clock, mode, source) VALUES ('a1','q-1',?,'gre','x','2026-01-01T10:00:00Z',0,'untimed','drill','Site')", (fam,))
        with self.store.connect() as con:
            first = [(r["id"], r["qtype"], r["correct"]) for r in Record(con, load_exam("gre"), {"timezone": "UTC"}).rows]        # read once, so it is kept
        with self.store.transaction() as con:
            moved.apply(con, self.pack())
        with self.store.connect() as con:
            after = [(r["id"], r["qtype"], r["correct"]) for r in Record(con, load_exam("gre"), {"timezone": "UTC"}).rows]
        self.assertEqual((first, after), ([("a1", "quant.old", 0)], [("a1", "quant.arithmetic", 0)]))

    def test_no_file_does_nothing(self):
        with self.store.transaction() as con:
            self.old(con, "q-1", "quant.old")
            self.assertEqual(moved.apply(con, validate_exam_dir(self.dir)), 0)

    def test_bad_lines_are_refused(self):
        for lines, why in (({"quant.old": "quant.nope"}, "not a topic"), ({"quant.algebra": "quant.data_analysis"}, "still a topic"), ({"quant.old.x": "quant.data_analysis"}, "needs a line for quant.old"),
                           ('{"quant.old": "quant.data_analysis", "quant.old": "quant.algebra"}', "twice"), ("[1]", "one object"), ("{", "moved.json"), ({"old": "quant.data_analysis"}, "old is not a topic")):
            with self.subTest(lines=lines), self.assertRaisesRegex(ExamPackError, why):
                moved.read(self.pack(lines))

    def test_the_shipped_files_are_good_and_run_at_start(self):
        for exam in list_exams():
            moved.read(load_exam(exam))
        with patch("smudge.moved.apply_all") as run:
            self.store.load_packs()
        run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
