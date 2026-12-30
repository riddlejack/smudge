"""Ways to study: what each deals, what it leaves on record, and that nothing comes back as new."""
import uuid
from unittest import mock

from smudge import ways
from tests.test_core_api import Http

SUBS = ["percents", "divisibility", "exponents", "fractions", "number_properties"]
STEP = {"ask": "What now?", "options": ["This", "That"], "answer": 0, "say": "This."}


def pack(ids):
    return {"ways": {"quant.arithmetic": ["lesson", "cards", "spot"]},
            "cards": [{"id": f"c{k}", "scope": "quant.arithmetic" + (".percents" if k < 2 else ""), "kind": "trap", "front": "F", "back": "B"} for k in range(5)],
            "spots": [{"scope": "quant.arithmetic", "ask": "Which tool?", "items": [{"id": f"s{k}", "text": f"T{k}", "answer": SUBS[k % 5], "why": "W"} for k in range(20)]}],
            "lessons": [{"scope": "quant.arithmetic", "idea": "I", "steps": ["One", "Two", "Three"], "worked": {"question": ids[0], "steps": ["a", "b", "c"]},
                         "faded": [{"question": i, "steps": [STEP] * 3} for i in ids[1:3]]}]}


class Ways(Http):
    bank = 0

    def setUp(self):
        super().setUp()
        self.call("POST", "/api/onboarding", {"exam": "gre", "stage": "own", "test_date": None, "timezone": "UTC"})
        with self.store.connect() as con:
            fams = con.execute("SELECT min(id) FROM questions WHERE type = 'quant.arithmetic' AND playable = 1 GROUP BY family ORDER BY 1").fetchall()
        self.ids = [r[0] for r in fams[:3]]
        p = mock.patch.object(ways, "pack_of", lambda exam: pack(self.ids))
        p.start()
        self.addCleanup(p.stop)

    def req(self):
        return str(uuid.uuid4())

    def right(self, qid):
        k = self.store.get_item(qid)["key"]
        return k["value"] if isinstance(k, dict) and "value" in k else k

    def topic(self, scope="quant.arithmetic"):
        return self.call("GET", f"/api/topics/{scope}")

    def test_topic_page_hides_the_text_of_new_questions_and_agrees_with_the_button(self):
        d = self.topic()
        self.assertTrue(all(q["title"] is None for q in d["questions"]))
        self.assertEqual(sum(q["state"] == "new" for q in d["questions"]), d["topic"]["new"])
        self.assertEqual([w["way"] for w in d["topic"]["ways"]], ["lesson", "cards", "spot", "tutor", "timed"])
        self.assertEqual([w["way"] for w in d["topic"]["ways"] if w.get("also")], ["tutor", "timed"])
        s = self.call("POST", "/api/sets", {"intent": "new", "scope": "quant.arithmetic", "n": 2, "request": self.req()})
        c = s["cards"][0]
        self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": 0, "given": self.right(c["question"]["id"]), "seconds": 9, "request": self.req()})
        got = {q["id"]: q for q in self.topic()["questions"]}
        self.assertEqual(got[c["question"]["id"]]["state"], "right")
        self.assertTrue(got[c["question"]["id"]]["title"])
        self.assertEqual(got[s["cards"][1]["question"]["id"]]["state"], "open")
        self.call("GET", "/api/topics/quant.nope", want=404)
        self.assertEqual(self.call("GET", "/api/practice")["costs"], [])        # one answer says nothing about a test

    def test_a_lesson_counts_only_what_was_done_alone(self):
        s = self.call("POST", "/api/ways/lesson", {"scope": "quant.arithmetic", "request": self.req()})
        self.assertEqual(([c.get("guide", {}).get("how") for c in s["cards"]], s["way"]), (["worked", "last", "all", None, None, None], "lesson"))
        last, every = s["cards"][1]["guide"]["steps"], s["cards"][2]["guide"]["steps"]
        self.assertEqual(["say" in x for x in last + every], [True, True, False, False, False, False])
        self.assertNotIn("answer", last[2])
        g = self.call("POST", f"/api/sets/{s['id']}/step", {"pos": 1, "step": 2, "given": 1})
        self.assertEqual((g["steps"][2]["given"], g["steps"][2]["options"][g["steps"][2]["answer"]]), (1, "This"))
        g = self.call("POST", f"/api/sets/{s['id']}/step", {"pos": 1, "step": 2, "given": 0})
        self.assertEqual(g["steps"][2]["given"], 1)                       # the first try stands
        self.call("POST", f"/api/sets/{s['id']}/reveal", {"pos": 0})
        for c in s["cards"][1:]:
            self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": c["pos"], "given": self.right(c["question"]["id"]), "seconds": 9, "request": self.req()})
        r = self.call("GET", f"/api/sets/{s['id']}/result")
        self.assertEqual((r["helped"], r["alone"]), (2, {"right": 3, "answered": 3}))
        d = self.topic()
        self.assertEqual((d["topic"]["right"], d["topic"]["answered"]), (3, 3))
        self.assertEqual(sum(q["helped"] for q in d["questions"]), 2)
        again = self.call("POST", "/api/ways/lesson", {"scope": "quant.arithmetic", "request": self.req()})
        self.assertTrue(all(c["met"] for c in again["cards"][:3]))        # back, and it says so
        self.assertFalse(any(c["met"] for c in again["cards"][3:]))

    def test_cards_come_back_when_due_and_never_touch_the_answers(self):
        d = self.call("GET", "/api/ways/cards?scope=quant.arithmetic")
        self.assertEqual((len(d["cards"]), d["counts"]["new"]), (5, 5))
        self.assertEqual(len(self.call("GET", "/api/ways/cards?scope=quant.arithmetic.percents")["cards"]), 2)
        self.assertEqual(len(self.call("GET", "/api/ways/cards?scope=quant")["cards"]), 5)
        r = self.req()
        for _ in range(2):
            self.assertEqual(self.call("POST", "/api/ways/cards/c0/grade", {"grade": "good", "request": r})["state"], "learning")
        self.assertEqual(self.call("GET", "/api/ways/cards?scope=quant.arithmetic")["counts"]["new"], 4)
        self.assertEqual(self.call("GET", "/api/ways")["days"][0]["card"], 1)
        self.assertEqual(self.topic()["topic"]["answered"], 0)

    def test_a_quick_round_is_mixed_says_what_was_seen_and_keeps_a_best(self):
        d = self.call("GET", "/api/ways/spot?scope=quant.arithmetic.percents")
        self.assertEqual((len(d["items"]), len(d["options"]), d["best"]), (12, 8, None))
        self.assertTrue(all(i["met"] is None and "answer" not in i for i in d["items"]))
        for k, i in enumerate(d["items"]):
            got = self.call("POST", f"/api/ways/spot/{i['id']}", {"given": SUBS[int(i["id"][1:]) % 5] if k else "percents", "ms": 2000, "round": d["round"], "request": self.req()})
        self.assertEqual(got["best"]["of"], 12)
        again = self.call("GET", "/api/ways/spot?scope=quant.arithmetic")
        self.assertTrue(all(i["met"] for i in again["items"] if i["id"] in {x["id"] for x in d["items"]}))
        self.assertEqual(self.topic()["topic"]["new"], len([q for q in self.topic()["questions"] if q["state"] == "new"]))

    def test_build_your_own_counts_what_it_deals(self):
        b = {"scopes": ["quant.arithmetic.percents", "quant.geometry"], "levels": [1, 2], "intent": "new", "n": 60}
        n = self.call("POST", "/api/ways/build/count", b)["n"]
        s = self.call("POST", "/api/ways/build", b | {"request": self.req()})
        self.assertEqual(len(s["cards"]), n)
        self.assertTrue(all(c["question"]["difficulty"] < 3 and (c["question"]["type"] == "quant.geometry" or c["question"]["subtype"] == "percents") for c in s["cards"]))
        t = self.call("POST", "/api/ways/build", {"scopes": ["quant.algebra"], "n": 5, "timed": True, "request": self.req()})
        self.assertEqual((t["section"]["state"], len(t["cards"])), ("ready", 5))
        self.assertGreater(t["section"]["seconds"], 5 * 60)

    def test_a_full_test_takes_its_questions_out_of_drills_until_it_is_dropped(self):
        before = self.topic()["topic"]["new"]
        o = self.call("GET", "/api/ways/test")
        self.assertEqual((o["sections"], o["questions"], o["short"]), (4, 54, []))
        r = self.req()
        tid = self.call("POST", "/api/tests", {"request": r})["id"]
        self.assertEqual(self.call("POST", "/api/tests", {"request": r})["id"], tid)
        t = self.call("GET", "/api/tests")["tests"]
        self.assertEqual((len(t), t[0]["ours"], sum(p["questions"] for p in t[0]["sections"])), (1, True, 54))
        self.assertLess(self.topic()["topic"]["new"], before)
        p = t[0]["sections"][0]
        s = self.call("POST", "/api/sections", {"section": p["section"], "test_id": tid, "test_section": p["id"], "request": self.req()})
        self.assertFalse(any(c["met"] for c in s["cards"]))
        self.call("POST", f"/api/sections/{s['section']['id']}/start")
        self.call("DELETE", f"/api/tests/{tid}", want=409)
        self.call("POST", f"/api/sections/{s['section']['id']}/finish", {"blind": False})
        self.assertEqual(self.call("GET", f"/api/sets/{s['id']}/result")["next_part"]["test_section"], "p2")

        self.assertIsNone(self.call("GET", f"/api/sets/{s['id']}/result")["test"])

    def take(self, tid, p, n):
        s = self.call("POST", "/api/sections", {"section": p["section"], "test_id": tid, "test_section": p["id"], "request": self.req()})
        self.call("POST", f"/api/sections/{s['section']['id']}/start")
        for c in s["cards"][:n]:
            self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": c["pos"], "given": self.right(c["question"]["id"]), "seconds": 5, "request": self.req()})
        self.call("POST", f"/api/sections/{s['section']['id']}/finish", {"blind": False})
        return self.call("GET", f"/api/sets/{s['id']}/result")

    def test_a_whole_test_ends_in_one_result_and_a_retake_never_replaces_the_first(self):
        tid = self.call("POST", "/api/tests", {"request": self.req()})["id"]
        parts = self.call("GET", "/api/tests")["tests"][0]["sections"]
        got = [self.take(tid, p, 1)["test"] for p in parts]
        self.assertEqual(([g is None for g in got], [p["right"] for p in got[-1]["sections"]]), ([True, True, True, False], [1] * 4))
        self.take(tid, parts[0], 3)
        p = self.call("GET", "/api/tests")["tests"][0]["sections"][0]
        self.assertEqual((p["right"], p["again"]["right"]), (1, 3))

    def test_the_key_stays_shut_while_its_question_is_on_the_clock(self):
        a = self.call("POST", "/api/sets", {"intent": "new", "scope": "quant.algebra", "n": 1, "request": self.req()})
        qid = a["cards"][0]["question"]["id"]
        self.call("POST", f"/api/sets/{a['id']}/answer", {"pos": 0, "given": self.right(qid), "seconds": 5, "request": self.req()})
        old = self.call("POST", "/api/sets", {"intent": "pick", "ids": [qid], "request": self.req()})
        with self.store.connect() as con:                                 # left open two days ago, so it no longer holds its question back
            con.execute("UPDATE sets SET opened_at = '2026-01-01T00:00:00Z' WHERE id = ?", (old["id"],))
        t = self.call("POST", "/api/ways/build", {"scopes": ["quant.algebra"], "intent": "again", "n": 1, "timed": True, "request": self.req()})
        self.call("POST", f"/api/sections/{t['section']['id']}/start")
        self.assertEqual(t["cards"][0]["question"]["id"], qid)
        self.call("POST", f"/api/sets/{old['id']}/answer", {"pos": 0, "given": "A", "request": self.req()}, want=409)
        self.call("POST", f"/api/sets/{old['id']}/reveal", {"pos": 0}, want=409)
        self.assertIsNone(self.call("GET", f"/api/questions/{qid}")["reveal"])

    def test_a_question_never_met_cannot_be_read(self):
        qid = next(q["id"] for q in self.topic()["questions"] if q["state"] == "new")
        self.call("GET", f"/api/questions/{qid}", want=409)
        s = self.call("POST", "/api/sets", {"intent": "pick", "ids": [qid], "request": self.req()})
        self.assertEqual(self.call("GET", f"/api/questions/{qid}")["hidden"], "not_tried")
        self.assertIsNone(s["cards"][0]["met"])

    def test_a_timed_set_of_your_own_leaves_the_next_timed_section_alone(self):
        name = lambda: self.call("POST", "/api/sections", {"section": "quant", "request": self.req()})["section"]["name"]  # noqa: E731
        first = name()
        t = self.call("POST", "/api/ways/build", {"scopes": ["quant.algebra"], "n": 5, "timed": True, "request": self.req()})
        self.call("POST", f"/api/sections/{t['section']['id']}/start")
        self.call("POST", f"/api/sections/{t['section']['id']}/finish", {"blind": False})
        self.assertEqual(name(), first)

    def test_counts_by_topic_follow_the_level(self):
        got = self.call("POST", "/api/ways/build/count", {"scopes": [], "levels": [3], "intent": "new"})
        one = self.call("POST", "/api/ways/build/count", {"scopes": ["quant.algebra"], "levels": [3], "intent": "new"})
        self.assertEqual(got["by"]["quant.algebra"], one["n"])
        self.assertLess(one["n"], self.topic("quant.algebra")["topic"]["new"])

    def test_a_lesson_is_the_topic_s_and_ends_on_questions_its_method_fits(self):
        with self.store.connect() as con:
            own = [r[0] for r in con.execute("SELECT max(id) FROM questions WHERE type = 'quant.arithmetic' AND subtype = 'percents' AND playable = 1 AND family NOT IN (SELECT family FROM questions WHERE id IN (?,?,?)) GROUP BY family LIMIT 2", self.ids)]
        p = pack(self.ids)
        p["lessons"][0]["alone"] = own
        with mock.patch.object(ways, "pack_of", lambda exam: p):
            s = self.call("POST", "/api/ways/lesson", {"scope": "quant.arithmetic.exponents", "request": self.req()})
            self.assertEqual((s["scope"], [c["question"]["id"] for c in s["cards"]]), ("quant.arithmetic", [*self.ids, *own]))
            self.assertEqual(next(w for w in self.topic("quant.arithmetic.exponents")["topic"]["ways"] if w["way"] == "lesson")["of"], self.topic()["topic"]["name"])

    def test_a_section_under_way_says_where_to_go_on(self):
        tid = self.call("POST", "/api/tests", {"request": self.req()})["id"]
        p = self.call("GET", "/api/tests")["tests"][0]["sections"][0]
        s = self.call("POST", "/api/sections", {"section": p["section"], "test_id": tid, "test_section": p["id"], "request": self.req()})
        self.call("POST", f"/api/sections/{s['section']['id']}/start")
        p = self.call("GET", "/api/tests")["tests"][0]["sections"][0]
        self.assertEqual((p["open"], p["right"]), (s["id"], None))

    def test_nonsense_is_refused_in_words(self):
        r, inf = self.req(), float("inf")
        s = self.call("POST", "/api/sets", {"intent": "new", "scope": "quant.algebra", "n": 1, "request": r})
        for path, body in (("ways/build/count", {"levels": [""]}), ("ways/build/count", {"levels": 3}), ("ways/build", {"n": "x", "request": self.req()}), ("sets", {"intent": "new", "n": inf, "request": self.req()}),
                           ("sets", {"intent": "pick", "ids": [{}], "request": self.req()}), ("ways/spot/s0", {"given": ["percents"]}), ("ways/spot/s0", {"given": "percents", "ms": inf}),
                           ("ways/cards/c0/grade", {"grade": "good", "ms": inf}), (f"sets/{s['id']}/answer", {"pos": 0, "given": "A", "seconds": inf}), (f"sets/{s['id']}/step", {"pos": inf, "step": 0, "given": 0})):
            self.call("POST", f"/api/{path}", body, want=400)
        self.call("POST", "/api/ways/build/count", {"scopes": [{}]}, want=404)


del Http
