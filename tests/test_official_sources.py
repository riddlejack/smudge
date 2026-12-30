"""Official tests. No publisher text here: the real files are checked by hand, these check the parts that must not break."""
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from smudge.jobs import JobError
from smudge.official import catalogue, fetch, library
from smudge.official.common import Parsed, Unreadable
from smudge.official.docx import Docx, NotWord
from smudge.official.spoken import number, tex
from smudge.store import Store

SRC = catalogue.BY_ID["lsat-lsac-2025-09"]


def parsed():
    items = [{"id": f"{SRC['id']}-s1-q0{n}", "exam": "lsat", "section": "lr", "type": "lr.flaw", "difficulty": 2, "response": {"kind": "one"}, "stem": f"Made up question number {n}?", "passage": None,
              "choices": [{"id": "A", "text": "yes"}, {"id": "B", "text": "no"}], "key": "A", "source": {"name": "t", "origin": "official"}} for n in (1, 2)]
    ids = [i["id"] for i in items]
    return Parsed(SRC["id"], "lsat", "T", [{"id": "s1", "section": "lr", "name": "LR", "minutes": 35, "question_ids": ids}], items, scale={"kind": "total", "low": 120, "high": 180, "table": {"0": 120, "1": 150, "2": 180}})


class Official(unittest.TestCase):
    def test_spoken_maths(self):
        for said, want in (("two thirds", r"\frac{2}{3}"), ("negative 2 comma 1", "(-2, 1)"), ("h squared", "h^{2}"), ("a cat sat", None)):
            self.assertEqual(tex(said), want)
        self.assertEqual((number("fourteen over five"), number("3,600")), ("14/5", "3600"))

    def test_only_publisher_addresses(self):
        with self.assertRaises(JobError):
            fetch.get("https://example.com/a.pdf", SRC["hosts"], "LSAC")
        for s in catalogue.SOURCES:
            self.assertTrue(s["url"].startswith("https://") and s["terms_url"])
            self.assertFalse(s.get("files") and s["publisher"] in ("College Board", "GMAC"))

    def test_bad_files(self):
        with self.assertRaises(NotWord):
            Docx(b"hello")
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("a.txt", "x")
        with tempfile.TemporaryDirectory() as d, self.assertRaises(Unreadable):
            library.from_upload(Store(Path(d)), catalogue.BY_ID["gre-ets-pt1"], "a.zip", z.getvalue())

    def test_save_score_remove(self):
        with tempfile.TemporaryDirectory() as d:
            st, p = Store(Path(d)), parsed()
            library.save(st, SRC, {"booklet": b"%PDF"}, p)
            self.assertEqual(library.public(st, SRC)["questions"], 2)
            with st.connect() as con:
                self.assertIsNone(library.score(con, SRC["id"], {}))
                self.assertEqual(library.score(con, SRC["id"], {"s1": [p.items[0]["id"]]})["total"], 150)
                con.execute("INSERT INTO exposures(family, question_id, at, kind) VALUES ('x', ?, 'now', 'shown')", (p.items[0]["id"],))
            library.remove(st, SRC)
            with st.connect() as con:
                left = [tuple(r) for r in con.execute("SELECT id, retired_at IS NOT NULL FROM questions")]
            self.assertEqual(left, [(p.items[0]["id"], 1)])
            self.assertEqual(library.public(st, SRC)["state"], "none")
            self.assertFalse(library.folder(st, SRC["id"]).exists())


class FirstTry(unittest.TestCase):
    def test_a_retake_never_moves_the_official_score(self):
        import json
        import sqlite3
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        con.executescript("CREATE TABLE tests(id, scale_json, sections_json); CREATE TABLE sections(test_id, test_section, set_id, state, started_at); CREATE TABLE answers(set_id, question_id, correct, mode)")
        scale = {"kind": "total", "table": {"0": 120, "1": 130, "2": 140}, "low": 120, "high": 180}
        con.execute("INSERT INTO tests VALUES ('t', ?, ?)", (json.dumps(scale), json.dumps([{"id": "s1"}])))
        con.executemany("INSERT INTO sections VALUES ('t', 's1', ?, 'done', ?)", [("first", "2026-01-01"), ("second", "2026-02-01")])
        con.executemany("INSERT INTO answers VALUES (?, ?, 1, 'full_test')", [("first", "q1"), ("second", "q1"), ("second", "q2")])
        self.assertEqual(library.score(con, "t")["total"], 130)


if __name__ == "__main__":
    unittest.main()
