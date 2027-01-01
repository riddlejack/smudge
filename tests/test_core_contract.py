"""The frozen contracts: schema, items, routes. If one of these fails, the docs and every lane must hear about it."""
import json
import os
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from smudge import bank, db, items, jobs
from smudge.api import all_routes
from smudge.exams import load_exam
from smudge.store import Store

ROOT = Path(__file__).resolve().parent.parent


def item(**kw):
    base = {
        "id": "gre-demo-1", "exam": "gre", "section": "quant", "type": "quant.algebra", "difficulty": 2, "response": {"kind": "one"},
        "stem": "If $x^2 < x$, which must be true?", "choices": [{"id": "A", "text": "$x < 0$"}, {"id": "B", "text": "$0 < x < 1$"}, {"id": "C", "text": "$x > 1$"}],
        "key": "B", "explanation": {"key_step": "Divide by x.", "full": "Only a proper fraction shrinks when squared."},
        "source": {"name": "Demo", "licence": "CC BY 4.0", "origin": "original"}, "key_origin": {"method": "computed", "detail": "Checked by trying values."},
    }
    return base | kw


class Items(unittest.TestCase):
    def setUp(self):
        self.gre = load_exam("gre")

    def test_good_item_passes(self):
        self.assertEqual(items.check_item(item(), self.gre), [])

    def test_bad_items_say_why(self):
        for change, word in (({"key": "D"}, "key"), ({"type": "quant.magic"}, "type"), ({"section": "verbal"}, "section"), ({"stem": " "}, "stem"),
                             ({"passage": "p1"}, "passage"), ({"colour": 1}, "unknown"), ({"key_origin": {}}, "key_origin"), ({"subtype": "nope"}, "subtype"),
                             ({"choices": [{"id": "A", "text": "x"}, {"id": "B", "text": "X."}]}, "same thing")):
            self.assertTrue(any(word in p for p in items.check_item(item(**change), self.gre)), (change, items.check_item(item(**change), self.gre)))

    def test_other_response_kinds(self):
        two = [{"id": "A", "text": "bold"}, {"id": "B", "text": "meek"}]
        good = [
            item(response={"kind": "many", "pick": 2}, key=["A", "B"]),
            item(response={"kind": "number"}, choices=[], key={"value": "3/4"}),
            item(response={"kind": "blanks", "slots": [{"id": "i", "choices": two}, {"id": "ii", "choices": two}]}, stem="She was {{i}} but never {{ii}}.", choices=[], key={"i": "A", "ii": "B"}),
            item(response={"kind": "grid", "slots": [{"id": "x", "label": "First"}, {"id": "y", "label": "Second"}]}, key={"x": "A", "y": "C"}),
        ]
        for g in good:
            self.assertEqual(items.check_item(g, self.gre), [])
        self.assertTrue(items.check_item(item(response={"kind": "many", "pick": 2}, key=["A"]), self.gre))
        self.assertTrue(items.check_item(item(response={"kind": "number"}, choices=[], key={"value": 0.75}), self.gre))

    def test_grading(self):
        num = item(response={"kind": "number"}, choices=[], key={"value": "2/3", "accept": ["0.667", ".666"]})
        for given, want in (("4/6", True), ("0.667", True), ("0.66", False), ("two", False), ("", None), ("1/0", False)):
            self.assertIs(items.grade(num, given)[0], want, given)
        self.assertIs(items.grade(item(), "b")[0], True)
        self.assertIs(items.grade(item(response={"kind": "many"}, key=["A", "C"]), "C, A")[0], True)
        self.assertIs(items.grade(item(response={"kind": "many"}, key=["A", "C"]), ["A"])[0], False)
        self.assertEqual(items.grade(item(response={"kind": "grid"}, key={"x": "A", "y": "C"}), {"x": "A", "y": "B"}), (False, {"x": True, "y": False}))

    def test_identity(self):
        a = item()
        self.assertEqual(items.family_of(a), items.family_of(item(id="copy-2", choices=a["choices"][::-1])))
        self.assertNotEqual(items.family_of(item(stem="What is the value of 3 - 4?")), items.family_of(item(stem="What is the value of 3 + 4?")))
        self.assertNotEqual(items.family_of(item(stem="Find x if x < 3 and y > 2")), items.family_of(item(stem="Find x if x < 5 and y > 2")))
        self.assertEqual(items.family_of(item(family="gre-parity")), "t:gre-parity")

    def test_public_has_no_key(self):
        self.assertFalse({"key", "explanation", "key_origin"} & set(items.public(item())))

    def test_pack_catches_repeats_and_bank_is_clean(self):
        pack = {"format": 1, "pack": "p", "exam": "gre", "title": "T", "licence": "CC BY 4.0", "items": [item(), item(id="gre-demo-2")]}
        self.assertTrue(any("same question" in e for e in bank.check_pack(pack)[0]))
        self.assertEqual(bank.main(["check"]), 0)

    def test_two_packs_cannot_share_a_passage_id(self):
        packs = [{"pack": n, "exam": "gre", "title": "T", "licence": "CC BY 4.0", "format": 1, "passages": [{"id": "gre-p-1", "exam": "gre", "kind": "prose", "body": n * 50}], "items": [item(id=f"gre-{n}-1", stem=f"What is {k} + 4?")]} for k, n in enumerate("ab")]
        ids, text = {}, {}
        first, second = (bank.check_pack(p, ids, text)[0] for p in packs)
        self.assertFalse(any("already used" in e for e in first), first)
        self.assertTrue(any("gre-p-1: passage id already used in a" in e for e in second), second)

    def test_one_question_may_serve_two_exams_of_a_family_only_with_one_answer(self):
        def pack(exam, **more):
            t = load_exam(exam).types[0]
            q = item(id=f"{exam}-demo-1", exam=exam, section=t["section"], type=t["id"], **more)
            q.pop("subtype", None)
            q["explanation"] = {**q["explanation"], "refs": [{"name": "Rule 1", "url": "https://example.org/", "read": "2026-12-26"}]}
            return {"format": 1, "pack": f"{exam}-p", "exam": exam, "title": "T", "licence": "CC BY 4.0", "items": [q]}

        def both(one, two):
            ids, text = {}, {}
            self.assertEqual(bank.check_pack(one, ids, text)[0], [])
            return bank.check_pack(two, ids, text)[0]

        turned, wrong = item()["choices"][::-1], next(c["id"] for c in item()["choices"] if c["id"] != item()["key"])
        self.assertEqual(both(pack("ube"), pack("nextgen-bar")), [])
        self.assertEqual(both(pack("ube"), pack("nextgen-bar", choices=turned)), [])
        self.assertTrue(any("with another key" in e for e in both(pack("ube"), pack("nextgen-bar", key=wrong))))
        self.assertTrue(any("same question as" in e for e in both(pack("ube"), pack("mcat"))))


class Database(unittest.TestCase):
    def test_old_records_carry_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "smudge.db"
            con = sqlite3.connect(path)
            con.executescript((db.MIGRATIONS_DIR / "001_first.sql").read_text(encoding="utf-8"))
            con.executescript("""
                CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT); INSERT INTO schema_meta VALUES ('schema_version', '1');
                INSERT INTO profile(id, exam_id, created_at) VALUES (1, 'gre', '2026-12-01T00:00:00+00:00');
                INSERT INTO questions(id, exam_id, section, qtype, difficulty, source, prompt, choices_json, answer_key)
                    VALUES ('q1', 'gre', 'quant', 'quant.algebra', 2, 'site', 'Which?', '["A) one", "B) two"]', 'B');
                INSERT INTO attempts(id, question_id, exam_id, session_id, answered_at, given, correct, clock, mode, source)
                    VALUES ('a1','q1','gre','s','2026-12-01T10:00:00+00:00','A',0,'section','drill','site'), ('a2','q1','gre','s','2026-12-04T10:00:00+00:00','B',1,'untimed','replay','site');
                INSERT INTO diagnoses(attempt_id, cause, stage, severity, evidence, fix, created_at) VALUES ('a1','X','setup','slip','e','f','2026-12-01');
                INSERT INTO notes(question_id, text, created_at) VALUES ('q1', 'slow down', '2026-12-01');
            """)
            con.commit(); con.close()
            store = Store(Path(tmp))
            with store.connect() as con:
                rows = con.execute("SELECT a.given_json, a.correct, a.first_sight, r.cause, q.key_json, q.choices_json FROM answers a JOIN questions q ON q.id = a.question_id"
                                   " LEFT JOIN reviews r ON r.answer_id = a.id ORDER BY a.answered_at").fetchall()
            self.assertEqual([tuple(r)[:5] for r in rows], [('"A"', 0, 1, "X", '"B"'), ('"B"', 1, 0, None, '"B"')])
            self.assertEqual([c["text"] for c in json.loads(rows[0]["choices_json"])], ["one", "two"])
            with store.connect() as con:
                self.assertEqual(con.execute("SELECT text, by FROM notes").fetchone()[:], ("slow down", "you"))
                self.assertEqual(con.execute("SELECT count(*) FROM exposures").fetchone()[0], 2)
            self.assertEqual(db.migrate(path), [])

    def test_items_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp))
            with store.transaction() as con:
                fam = store.put_item(con, item(family="t:parity", variant="7"))
            got = store.get_item("gre-demo-1")
            self.assertEqual((fam, got["key"], got["family"], got["source"]["origin"]), ("t:parity", "B", "t:parity", "original"))
            self.assertEqual(items.check_item({k: v for k, v in got.items()}, load_exam("gre")), [])

    def test_job_reports_result_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp))

            def bad(job):
                raise jobs.JobError("The publisher did not answer.", "Try again later.")

            for work, state in ((lambda job: {"made": 5}, "done"), (bad, "failed")):
                jid = jobs.start(store, "make", work)
                for _ in range(200):
                    j = jobs.get(store, jid)
                    if j["state"] != "running":
                        break
                    import time
                    time.sleep(0.01)
                self.assertEqual(j["state"], state)
            self.assertEqual(j["error"]["fix"], "Try again later.")


class Contract(unittest.TestCase):
    def test_every_route_in_the_docs_exists_and_the_other_way_round(self):
        docs = set(re.findall(r"`(GET|POST|PATCH|DELETE) (/[^`? ]+)", (ROOT / "docs/API.md").read_text(encoding="utf-8")))
        code = {(r.method, r.pattern) for r in all_routes()}
        self.assertEqual(docs - code - {("GET", "/providers")}, set())
        self.assertEqual(code - docs, set())

    def test_one_brand(self):
        from smudge import brand
        self.assertEqual(brand.NAME, json.loads((ROOT / "src/smudge/brand.json").read_text(encoding="utf-8"))["name"])

    def test_a_record_made_under_an_earlier_name_is_opened_where_it_is(self):
        from unittest import mock

        from smudge import brand, store
        with tempfile.TemporaryDirectory() as t, mock.patch.object(brand, "WAS", ["older", "oldest"]), mock.patch.object(store.Path, "home", return_value=Path(t)), mock.patch.dict("os.environ"):
            for n in (brand.HOME_ENV, "OLDER_HOME", "OLDEST_HOME"):
                os.environ.pop(n, None)
            home = Path(t).resolve()
            self.assertEqual(store.default_data_dir(), home / brand.HOME_DIR)      # someone new
            old = Store(home / ".oldest", db_name="oldest.db")
            old.set_setting("kept", "yes")
            self.assertEqual(store.default_data_dir(), home / ".oldest")
            self.assertEqual(Store().get_setting("kept"), "yes")
            self.assertEqual([f.name for f in (home / ".oldest").glob("*.db")], ["oldest.db"])
            os.environ["OLDER_HOME"] = str(home / "chosen")
            self.assertEqual(store.default_data_dir(), home / "chosen")
            (home / brand.HOME_DIR).mkdir()
            os.environ.pop("OLDER_HOME")
            self.assertEqual(store.default_data_dir(), home / brand.HOME_DIR)


if __name__ == "__main__":
    unittest.main()
