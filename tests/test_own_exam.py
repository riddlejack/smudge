"""Adding an exam: the outline readers, the checks on an AI's draft, the pack, and the blind check that decides what counts."""
from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from smudge import items, own
from smudge.exams import ExamPackError, _about, list_exams, load_exam
from smudge.jobs import JobError
from smudge.store import Store

OUTLINE = """Barista Certificate
Domain 1: Brewing (40% of scored content)
  1.1 Grind size
  1.2 Water temperature
Domain 2: Milk (35%)
  - Steaming
Domain 3: Cleaning and safety (20-30%)
"""


class Fake:
    """An AI that says what the test tells it to."""

    def __init__(self, reply):
        self.reply, self.cwd, self.asked = reply, Path("."), []

    def run(self, ask, turn):
        self.asked.append(ask.text)
        turn.text(json.dumps(self.reply(ask.text)))

    def forget(self, thread):
        pass


def chat(**who):
    ps = [{"id": k, "name": k.title(), "installed": True, "signed_in": True, "default": "m", "models": [{"id": "m", "name": "M"}]} for k in who]
    return SimpleNamespace(providers={k: Fake(v) for k, v in who.items()}, usable=lambda: list(ps), host=SimpleNamespace(default=lambda: {}))


def question(n, right="Hot"):
    return {"topic": "grind_size", "difficulty": 2, "stem": f"Which one fits idea number {n} about coffee best?", "right": right, "wrong": [f"Cold {n}", f"Warm {n}", f"Iced {n}"], "why": "Because it does.", "trap": "Warm is close."}


def solver(bad=(), asleep=False):
    """Answers a sheet: right on everything, except it calls a question sound=False when its stem holds one of `bad`."""
    def reply(text):
        out = []
        for block in text.split("\n\n"):
            head, _, rest = block.partition("\n")
            n, dot, stem = head.partition(". ")
            if not dot or not n.isdigit():
                continue
            picks = {x[3:]: x[0] for x in rest.split("\n")}
            broken = "pens" in stem and not asleep or any(b in stem for b in bad)
            out.append({"n": int(n), "answer": picks.get("Hot") or picks.get("1 hour 25 minutes") or "A", "ok": not broken, "why": "Broken." if broken else ""})
        return {"answers": out}
    return reply


class OwnExam(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name))

    def made(self):
        return own.save(self.store, own.by_hand(OUTLINE, "Barista"), OUTLINE, "pasted text", None)

    def test_outline_by_code(self):
        d = own.check_draft(own.by_hand(OUTLINE, "Barista"))
        self.assertEqual([(a["name"], a["percent"]) for a in d["areas"]], [("Brewing", 40), ("Milk", 35), ("Cleaning and safety", 25)])
        self.assertEqual(d["areas"][0]["topics"], ["Grind size", "Water temperature"])
        plain = own.by_hand("Algebra\n  Lines\n  Curves\nGeometry\n  Circles")
        self.assertEqual([(a["name"], a["topics"]) for a in plain["areas"]], [("Algebra", ["Lines", "Curves"]), ("Geometry", ["Circles"])])

    def test_page_to_text(self):
        t = own.from_page(b"<html><nav>Menu</nav><h2>Domain 1 (60%)</h2><ul><li>One</li></ul><script>x()</script><h2>Domain 2 (40%)</h2></html>")
        self.assertEqual(t.split("\n"), ["Domain 1 (60%)", "One", "Domain 2 (40%)"])

    def test_private_address_refused(self):
        for u in ("http://127.0.0.1:8765/", "http://localhost/", "file:///etc/passwd", "http://169.254.1.1/"):
            with self.assertRaises(JobError):
                own.from_link(u) if u.startswith("http") else own._public(u)

    def test_draft_problems_in_words(self):
        for d, says in (({"name": "", "areas": []}, "name"), ({"name": "X", "areas": []}, "no areas"),
                        ({"name": "X", "areas": [{"name": "A", "percent": 30}, {"name": "B", "percent": 30}]}, "add up"),
                        ({"name": "X", "areas": [{"name": "A", "percent": 30}, {"name": "B"}]}, "no share")):
            with self.assertRaises(JobError) as e:
                own.check_draft(d)
            self.assertIn(says, e.exception.message)

    def test_numbers_an_ai_made_up_are_cleared(self):
        d = own.check_draft({"name": "Barista", "minutes": 90, "questions": 60, "pass": "700", "areas": [{"name": "Brewing", "percent": 40}, {"name": "Milk", "percent": 35}, {"name": "Latte sculpture", "percent": 25}]})
        notes = own.not_in_text(d, OUTLINE)
        self.assertEqual((d["minutes"], d["questions"], d["pass"]), (None, None, None))
        self.assertEqual(d["areas"][0]["percent"], 40)
        self.assertTrue(any("Latte" in n for n in notes))
        d["areas"][0]["percent"] = 41
        own.not_in_text(d, OUTLINE)
        self.assertIsNone(d["areas"][1]["percent"])

    def test_pack_is_private_and_marked(self):
        p = self.made()
        self.assertEqual(p.id, "own-barista")
        self.assertTrue(p.path.is_relative_to(Path(self.tmp.name).resolve()) or str(p.path).startswith(self.tmp.name))
        self.assertEqual((p.card()["group"], p.card()["status"]), ("Added by you", "outline"))
        self.assertTrue(p.card()["own"])
        self.assertTrue(any("not checked" in m for m in p.card()["missing"]))
        self.assertAlmostEqual(sum(t["test_weight"] for t in p.types), 100, delta=.1)
        self.assertNotIn(p.id, list_exams())
        self.assertEqual(self.made().id, "own-barista-2")

    def test_only_checked_questions_are_kept(self):
        p = self.made()
        c = chat(claude=lambda t: {"questions": [question(i) for i in range(7)] + [question(8) | {"wrong": ["one"]}], "cards": [{"front": "Crema", "back": "The foam on an espresso."}]}, codex=solver(bad=("number 3",)))
        pair = own.who(c)
        self.assertEqual([x["provider"] for x in pair], ["claude", "codex"])
        got = own.write(self.store, c, p, 15, "", p.types[0]["id"], SimpleNamespace(step=lambda *a, **k: None), pair)
        self.assertEqual((got["made"], got["kept"], got["cards"], len(got["turned_away"])), (8, 6, 1, 2))
        with self.store.connect() as con:
            rows = con.execute("SELECT * FROM questions WHERE exam_id = ?", (p.id,)).fetchall()
        for r in rows:
            it = Store.row_item(r)
            self.assertEqual((it["source"]["origin"], it["key_origin"]["method"]), ("generated", "model"))
            self.assertIn("Made by your AI", it["source"]["name"])
            self.assertIn("No person has checked it", it["key_origin"]["detail"])
            self.assertEqual(next(x["text"] for x in it["choices"] if x["id"] == it["key"]), "Hot")
        self.assertNotIn('"key"', c.providers["codex"].asked[0])
        self.assertEqual(load_exam(p.id, self.store.custom_exams_dir).card()["status"], "starter")

    def test_same_ai_checks_in_a_fresh_chat_and_says_so(self):
        p = self.made()
        c = chat(claude=lambda t: solver()(t) if "You check exam" in t else {"questions": [question(i) for i in range(5)], "cards": []})
        got = own.write(self.store, c, p, 5, "", p.types[0]["id"], SimpleNamespace(step=lambda *a, **k: None), own.who(c))
        self.assertFalse(got["fresh_eyes"])
        with self.store.connect() as con:
            self.assertIn("same AI", con.execute("SELECT key_origin_json FROM questions WHERE exam_id = ?", (p.id,)).fetchone()[0])

    def test_a_checker_that_was_not_reading_does_not_count(self):
        p = self.made()
        c = chat(claude=lambda t: {"questions": [question(1)], "cards": []}, codex=solver(asleep=True))
        with self.assertRaises(JobError) as e:
            own.write(self.store, c, p, 5, "", p.types[0]["id"], SimpleNamespace(step=lambda *a, **k: None), own.who(c))
        self.assertIn("broke on purpose", e.exception.message)

    def test_removed_leaves_the_list_and_keeps_the_outline(self):
        p = self.made()
        own.remove(self.store, p.id)
        self.assertNotIn(p.id, list_exams(self.store.custom_exams_dir))
        self.assertTrue(list((self.store.data_dir / "exams-removed").glob("own-barista-*/outline.txt")))
        with self.assertRaises(JobError):
            own.remove(self.store, "../../x")


class Forms(unittest.TestCase):
    ITEM = {"key": {"cash": {"value": "4200", "tolerance": 1}, "side": "B"}, "response": {"kind": "form", "slots": [{"id": "cash", "label": "Cash"}, {"id": "side", "label": "Side", "choices": [{"id": "A", "text": "Debit"}, {"id": "B", "text": "Credit"}]}]}}

    def test_each_row_and_the_whole(self):
        self.assertEqual(items.grade(self.ITEM, {"cash": "$4,200", "side": "b"}), (True, {"cash": True, "side": True}))
        self.assertEqual(items.grade(self.ITEM, {"cash": "4199.5"}), (False, {"cash": True, "side": False}))
        self.assertEqual(items.grade(self.ITEM, {}), (None, {}))


class About(unittest.TestCase):
    def test_every_pack_describes_itself(self):
        for e in list_exams():
            p = load_exam(e)
            self.assertIn("group", p.about, e)
            if p.card()["edition"]:                 # added since December 2026: say who runs it, how it is asked and what is missing
                for k in ("body", "links", "question_formats", "missing"):
                    self.assertTrue(p.card()[k], f"{e}: {k}")
                self.assertTrue(p.scale.get("shown"), e)

    def test_bad_descriptions(self):
        for x in ({"group": "Nope"}, {"status": "done"}, {"edition": {"year": "2027", "checked": "today"}}, {"links": [{"name": "x"}]}, {"question_formats": [{"name": "Essay", "here": "no"}]}, {"scale": {"kind": "points"}}):
            with self.assertRaises(ExamPackError):
                _about({"scale": {"min": 0, "max": 1}} | x, "x")


if __name__ == "__main__":
    random.seed(1)
    unittest.main()
