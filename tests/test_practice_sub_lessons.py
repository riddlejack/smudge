"""Lessons and quick rounds of a sub-topic's own, on a made-up exam. A topic with one lesson for the whole of it is in test_practice_ways."""
import copy
import json
import tempfile
import unittest
import uuid

from smudge import exams, ways
from tests import made_up
from tests.made_up import OWN, qid
from tests.test_core_api import Http


class Checker(unittest.TestCase):
    def bad(self, change):
        d = copy.deepcopy(made_up.study())
        change(d)
        with tempfile.TemporaryDirectory() as tmp, made_up.shipped(tmp, d):
            return "\n".join(ways.check(made_up.EXAM))

    def lesson(self, d, scope):
        return next(x for x in d["lessons"] if x["scope"] == scope)

    def test_a_sub_topic_may_have_its_own_lesson_and_round(self):
        self.assertEqual(self.bad(lambda d: None), "")

    def test_it_says_what_is_wrong(self):
        green, loops = "m.tea.green", "m.knots.loops"
        for want, change in {
            "lesson m.tea.gren: this exam has no such topic or sub-topic": lambda d: self.lesson(d, green).update(scope="m.tea.gren"),
            "round m.tea.gren: this exam has no such topic or sub-topic": lambda d: d["spots"][1].update(scope="m.tea.gren"),
            f"lesson {green}: there are 2 of them": lambda d: d["lessons"].append(self.lesson(d, green)),
            f"lesson {green}: '{qid(loops, 5)}' is not a question of this sub-topic. It is in {loops}": lambda d: self.lesson(d, green)["worked"].update(question=qid(loops, 5)),
            f"lesson {green}: 'nope' is not a question of this sub-topic": lambda d: self.lesson(d, green)["worked"].update(question="nope"),
            f"lesson {green}: alone '{qid('m.tea.black', 5)}' is not a question of this sub-topic": lambda d: self.lesson(d, green).update(alone=[qid("m.tea.black", 5)]),
            f"lesson m.tea: the lesson for {green} already teaches with the idea in '{qid(green, 0)}'": lambda d: self.lesson(d, "m.tea").update(alone=[qid(green, 0)]),
            f"round {green}: a sub-topic's round needs its own `options`": lambda d: d["spots"][1].pop("options"),
            "ways m.tea.green: this exam has no such topic": lambda d: d["ways"].update({green: ["lesson", "tutor"]}),
            "ways m.knots: there are no lesson here": lambda d: d.update(lessons=[x for x in d["lessons"] if "knots" not in x["scope"]]),
        }.items():
            with self.subTest(want):
                self.assertIn(want, self.bad(change))

    def test_a_lesson_needs_something_left_to_do_alone(self):
        with tempfile.TemporaryDirectory() as tmp, made_up.shipped(tmp):
            few = {q["id"]: q for q in (made_up.question("m.knots", u, n, k) for u, n in made_up.SUBS["m.knots"] for k in range(3))}
            self.assertIn("lesson m.knots.loops: nothing is left in it to do alone", "\n".join(ways.check(made_up.EXAM, few)))


class Lessons(Http):
    bank = 0

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app = made_up.shipped(tmp.name)
        app.__enter__()
        self.addCleanup(app.__exit__, None, None, None)
        super().setUp()
        self.call("POST", "/api/onboarding", {"exam": made_up.EXAM, "stage": "own", "test_date": None, "timezone": "UTC"})

    def req(self):
        return str(uuid.uuid4())

    def open(self, scope):
        return self.call("POST", "/api/ways/lesson", {"scope": scope, "request": self.req()})

    def finish(self, s):
        self.call("POST", f"/api/sets/{s['id']}/reveal", {"pos": 0})
        for c in s["cards"][1:]:
            self.answer(s, c)

    def answer(self, s, c, right=True):
        key = self.store.get_item(c["question"]["id"])["key"]
        self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": c["pos"], "given": key if right else "ABCD"["ABCD".index(key) - 1], "seconds": 9, "request": self.req()})

    def page(self, scope):
        return self.call("GET", f"/api/topics/{scope}")

    def way(self, scope, way="lesson"):
        return next((w for w in self.page(scope)["topic"]["ways"] if w["way"] == way), None)

    def ids(self, s):
        return [c["question"]["id"] for c in s["cards"]]

    def test_each_opens_from_its_sub_topic_resumes_finishes_and_shows_as_done(self):
        for scope in OWN:
            with self.subTest(scope):
                self.assertEqual((self.way(scope)["scope"], self.way(scope)["done_at"]), (scope, None))
                s = self.open(scope)
                self.assertEqual((s["scope"], self.ids(s)[:3]), (scope, [qid(scope, k) for k in range(3)]))
                self.assertEqual([c.get("guide", {}).get("how") for c in s["cards"]], ["worked", "last", "all", None, None, None])
                self.assertEqual({f"{c['question']['type']}.{c['question']['subtype']}" for c in s["cards"]}, {scope})
                g = self.call("POST", f"/api/sets/{s['id']}/step", {"pos": 2, "step": 0, "given": 1})
                back = self.open(scope)
                self.assertEqual((back["id"], back["cards"][2]["guide"]), (s["id"], g))
                self.finish(back)
                r = self.call("GET", f"/api/sets/{s['id']}/result")
                self.assertEqual((r["helped"], r["alone"]), (2, {"right": 3, "answered": 3}))
                self.assertIsNotNone(self.way(scope)["done_at"])

    def test_a_sub_topic_without_one_opens_its_topic_s(self):
        self.assertEqual((self.way("m.tea.white")["scope"], self.way("m.tea.white")["of"]), ("m.tea", "Tea"))
        self.assertEqual(self.open("m.tea.white")["scope"], "m.tea")
        self.assertIsNone(self.way("m.knots.splices"))
        self.call("POST", "/api/ways/lesson", {"scope": "m.knots.splices", "request": self.req()}, want=404)

    def test_a_topic_lists_its_lessons_in_order_and_says_which_are_done(self):
        rows = self.page("m.tea")["lessons"]
        self.assertEqual([(x["scope"], x["name"], x["done_at"], x["open"], x["next"]) for x in rows],
                         [("m.tea", "Tea", None, None, True), ("m.tea.green", "Green tea", None, None, False), ("m.tea.black", "Black tea", None, None, False), ("m.tea.oolong", "Oolong", None, None, False)])
        self.finish(self.open("m.tea"))
        s = self.open("m.tea.black")
        self.call("POST", f"/api/sets/{s['id']}/reveal", {"pos": 0})
        rows = {x["scope"]: x for x in self.page("m.tea")["lessons"]}
        self.assertTrue(rows["m.tea"]["done_at"])
        self.assertEqual((rows["m.tea.black"]["open"], rows["m.tea.black"]["next"]), ({"id": s["id"], "left": 5, "total": 6}, True))       # the one left part way comes first
        self.assertEqual(self.way("m.tea")["scope"], "m.tea.black")
        self.open("m.tea.green")
        with self.store.transaction() as con:
            con.execute("UPDATE sets SET opened_at = '2026-01-01T00:00:00Z' WHERE id = ?", (s["id"],))
        self.assertEqual(self.way("m.tea")["scope"], "m.tea.green")                  # of two, the one opened last
        self.assertEqual([x["scope"] for x in self.page("m.knots")["lessons"]], ["m.knots.loops", "m.knots.hitches"])
        self.assertEqual(self.open("m.knots")["scope"], "m.knots.loops")            # none for the whole topic: the next one in it
        self.assertEqual(self.page("m.tea.green")["lessons"], [])

    def miss(self, scope, wrong, right=0):
        s = self.call("POST", "/api/sets", {"intent": "pick", "ids": [qid(scope, k) for k in range(3, 3 + wrong + right)], "request": self.req()})
        for c in s["cards"]:
            self.answer(s, c, right=c["pos"] >= wrong)

    def test_the_sub_topic_that_costs_most_comes_first(self):
        self.miss("m.knots.loops", 1, 4)
        self.assertEqual(self.way("m.knots")["scope"], "m.knots.loops")
        self.assertIsNone(self.call("GET", "/api/practice")["learn"])               # one miss may be a slip
        self.miss("m.tea.oolong", 2, 3)
        self.miss("m.tea.black", 4, 1)
        self.assertEqual(self.way("m.tea")["scope"], "m.tea.black")
        want = {"scope": "m.tea.black", "name": "Black tea", "missed": 4, "tried": 5, "where": "Black tea"}
        self.assertEqual(self.call("GET", "/api/practice")["learn"], want)
        row = next(x for x in self.call("GET", "/api/today")["more"] if x["id"].startswith("learn:"))
        self.assertEqual((row["title"], row["to"]), ("Learn Black tea", "/practice/m.tea/black"))
        self.finish(self.open("m.tea.black"))
        self.assertEqual(self.call("GET", "/api/practice")["learn"]["scope"], "m.tea.oolong")

    def test_a_question_a_lesson_teaches_with_is_not_used_up_by_another(self):
        self.miss("m.tea.green", 0, 6)                                              # leaves green-09, which the lesson for all of Tea teaches with
        s = self.open("m.tea.green")
        self.assertEqual(self.ids(s), [qid("m.tea.green", k) for k in range(3)])
        taught = {i for x in made_up.study()["lessons"] for i in ways.taught(x)}
        self.assertFalse(set(self.ids(self.open("m.tea"))[3:]) & taught)

    def test_a_lesson_done_stays_done_when_its_topic_is_renamed_or_split(self):
        self.finish(self.open("m.knots.hitches"))
        self.finish(self.open("m.tea.oolong"))
        on = self.open("m.tea.green")
        with self.store.transaction() as con:                                       # as if it was all done under the old names
            for new, old in (("m.knots.hitches", "m.rope"), ("m.tea.oolong", "m.leaves.half"), ("m.tea.green", "m.leaves.green")):
                con.execute("UPDATE sets SET scope = ? WHERE scope = ?", (old, new))
        (exams.BUILTIN_EXAMS_DIR / made_up.EXAM / "moved.json").write_text(json.dumps({"m.rope": "m.knots.hitches", "m.leaves": "m.tea", "m.leaves.green": "m.tea.green"}), encoding="utf-8")
        self.store.load_packs()
        with self.store.connect() as con:                                           # oolong had no line of its own, so its set now names the whole topic
            self.assertEqual({r[0] for r in con.execute("SELECT scope FROM sets")}, {"m.knots.hitches", "m.tea", "m.tea.green"})
        self.assertEqual([(x["scope"], bool(x["done_at"]), bool(x["open"])) for x in self.page("m.tea")["lessons"]],
                         [("m.tea", False, False), ("m.tea.green", False, True), ("m.tea.black", False, False), ("m.tea.oolong", True, False)])
        self.assertTrue(self.way("m.knots.hitches")["done_at"])
        self.assertIsNone(self.way("m.knots.loops")["done_at"])
        again = self.open("m.tea.green")
        self.assertEqual((again["id"], [c.get("guide") for c in again["cards"]]), (on["id"], [c.get("guide") for c in on["cards"]]))

    def test_a_quick_round_opens_from_its_sub_topic(self):
        for scope, got in {"m.tea.green": "m.tea.green", "m.tea.white": "m.tea", "m.tea": "m.tea", "m.knots": "m.knots.loops"}.items():
            d = self.call("GET", f"/api/ways/spot?scope={scope}")
            self.assertEqual((d["scope"], self.way(scope, "spot")["scope"]), (got, got))
            self.assertEqual(len(d["items"]), 12)
        for i in d["items"]:
            last = self.call("POST", f"/api/ways/spot/{i['id']}", {"given": "first", "ms": 900, "round": d["round"], "request": self.req()})
        self.assertEqual(last["best"]["of"], 12)
        self.assertEqual((self.way("m.knots.loops", "spot")["best"], self.way("m.knots.hitches", "spot")["best"]), (last["best"], None))
        self.assertEqual(self.way("m.knots", "spot")["scope"], "m.knots.hitches")   # the one not done yet

    def test_a_whole_test_leaves_the_lessons_their_questions(self):
        self.call("POST", "/api/tests", {"request": self.req()})
        for scope in (*OWN, "m.tea"):
            self.assertEqual(self.open(scope)["cards"][0]["met"], None, scope)


del Http
