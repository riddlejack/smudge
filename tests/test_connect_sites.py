import json
import shutil
import tempfile
import unittest
from pathlib import Path

from smudge.connect import sites
from smudge.store import Store

EXAMPLE = Path(__file__).resolve().parent.parent / "connectors/sites/example"


class Sites(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))
        self.store.set_profile("gre")

    def tearDown(self):
        self.tmp.cleanup()

    def site(self, code, **over):
        d = Path(self.tmp.name) / "sites" / "made-up"
        d.mkdir(parents=True, exist_ok=True)
        (d / "site.json").write_text(json.dumps(json.loads((EXAMPLE / "site.json").read_text(encoding="utf-8")) | {"id": "made-up"} | over), encoding="utf-8")
        (d / "connector.py").write_text(code, encoding="utf-8")
        return sites.load(d)

    def test_example_pulls_once(self):
        s = sites.load(EXAMPLE)
        self.assertEqual(sites.pull(self.store, s), {"added": 3, "already": 0, "missed": 2, "unclear": []})
        self.assertEqual(sites.pull(self.store, s), {"added": 0, "already": 0, "missed": 0, "unclear": []})
        self.store.set_setting("site:example-prep:gre", None)
        self.assertEqual(sites.pull(self.store, s)["already"], 3)
        with self.store.connect() as con:
            a = con.execute("SELECT q.type AS qtype, a.correct, a.seconds, a.source, a.aided, q.stem FROM answers a JOIN questions q ON q.id = a.question_id ORDER BY a.answered_at").fetchall()
        self.assertEqual([(x["qtype"], x["correct"], x["seconds"], x["source"]) for x in a][1:], [("quant.algebra", 0, 131, "Example Prep"), ("verbal.se", 0, 58, "Example Prep")])
        self.assertFalse(any(x["aided"] for x in a))
        self.assertFalse(any(x["stem"] for x in a))

    def test_question_text_is_refused(self):
        ok = {"id": "1", "topic": "Algebra", "correct": True, "at": "2026-12-01T10:00:00Z"}
        lines = [ok | {"stem": "If x is 3, what is y?"}, ok | {"given": "If a train leaves the station at noon and travels west at"}, ok | {"topic": "Poetry"}, ok | {"correct": "yes"},
                 ok | {"at": "2026-12-01"}, ok]
        s = self.site("import json\nfor r in json.loads(" + repr(json.dumps(lines)) + "): print(json.dumps(r))\nprint('hello')")
        good, bad = sites.run(s, "gre")
        self.assertEqual(good, [ok])
        self.assertEqual(len(bad), 6)
        self.assertIn("stem is not a result", bad[0])
        self.assertIn("Never send question text", bad[1])
        sites.pull(self.store, s)
        self.assertIsNone(self.store.get_setting("site:made-up:gre"))        # a bad line: ask for the same stretch again

    def test_failures_are_said(self):
        with self.assertRaisesRegex(sites.SiteError, "Signed out"):
            sites.run(self.site("import sys; print('Signed out. Sign in again.', file=sys.stderr); sys.exit(2)"), "gre")
        with self.assertRaises(sites.SiteError):
            sites.run(self.site("import time; time.sleep(30)"), "gre", timeout=0.3)
        with self.assertRaisesRegex(sites.SiteError, "LSAT"):
            sites.run(self.site("pass"), "lsat")
        with self.assertRaisesRegex(sites.SiteError, "quant.magic"):
            self.site("pass", topics={"Magic": "quant.magic"})


if __name__ == "__main__":
    unittest.main()
