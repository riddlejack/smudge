"""The routes core owns, over real HTTP: a stranger's first hour, a messy file, and a big record."""
import http.client
import io
import json
import random
import tempfile
import threading
import time
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smudge import fsrs, importer, sets, tools
from smudge.api.http import ApiError
from smudge.server import create_server
from smudge.store import Store
from tests.test_core_deal import fill


class Http(unittest.TestCase):
    exam, bank = "gre", 200

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name))
        self.srv, _ = create_server(self.store, port=0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        if self.bank:
            with self.store.transaction() as con:
                con.execute("UPDATE questions SET retired_at = 'x'")            # only the made-up bank below
                con.execute("DELETE FROM words")
            fill(self.store, random.Random(1), self.bank)

    def call(self, method, path, body=None, want=200):
        con = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=20)
        con.request(method, path, None if body is None else json.dumps(body), {"Content-Type": "application/json"})
        r = con.getresponse()
        raw = r.read()
        con.close()
        self.assertEqual(r.status, want, raw[:300])
        return json.loads(raw) if r.headers["Content-Type"].startswith("application/json") else raw

    def begin(self, stage="starting", **kw):
        return self.call("POST", "/api/onboarding", {"exam": "gre", "stage": stage, "test_date": None, "timezone": "America/Chicago"} | kw)


class FirstHour(Http):
    def test_from_nothing_to_a_next_step(self):
        self.assertEqual(self.call("GET", "/api/today", want=409)["error"]["code"], "no_profile")
        self.begin()
        t = self.call("GET", "/api/today")
        self.assertEqual((t["main"]["id"], t["main"]["to"]), ("learn:quant.arithmetic", "/practice/quant.arithmetic"))      # the GRE's page says where a beginner starts
        first = t["more"][0]
        self.assertEqual((first["id"], first["start"]["intent"]), ("first", "first"))
        self.assertLess(len(json.dumps([t["main"]["title"], t["why"], *[(m["title"], m["meta"]) for m in t["more"]]]).split()), 120)
        p = self.call("GET", "/api/progress")
        self.assertEqual((p["misses_a_test"], p["need"], {x["state"] for x in p["topics"]}), (None, 20, {"new"}))
        s = self.call("POST", "/api/sets", first["start"] | {"request": "tap"})
        self.assertEqual({c["question"]["section"] for c in s["cards"]}, {"quant", "verbal"})
        self.assertNotIn('"key"', json.dumps(s))
        for c in s["cards"]:
            self.call("POST", f"/api/sets/{s['id']}/shown", {"pos": c["pos"]})
            r = self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": c["pos"], "given": "A", "seconds": 40, "request": f"a{c['pos']}"})
            self.assertEqual((r["correct"], r["reveal"]["key"]), (False, "B"))
        r = self.call("GET", f"/api/sets/{s['id']}/result")
        self.assertEqual((r["right"], r["answered"], bool(r["set"]["closed_at"]), r["more"]["n"] > 0), (0, len(s["cards"]), True, True))
        t = self.call("GET", "/api/today")
        self.assertEqual((t["main"]["kind"], t["main"]["start"]["intent"], t["week"]["answered"]), ("set", "new", len(s["cards"])))
        self.assertNotIn("the most", t["why"])                             # ten answers prove nothing yet
        miss = self.call("GET", "/api/review?state=resting")["misses"][0]
        self.assertEqual(self.call("PATCH", f"/api/review/{miss['id']}", {"note": "read too fast"})["note"], "read too fast")
        self.assertEqual(self.call("PATCH", f"/api/review/{miss['id']}", {"cause": "unsure"})["cause_label"], "Cannot tell")
        self.assertEqual(self.call("GET", f"/api/review/{miss['id']}")["page"]["reveal"]["key"], "B")
        fresh = next(q["id"] for q in [c["question"] for c in self.call("POST", "/api/sets", {"intent": "new", "n": 1, "request": "z"})["cards"]])
        page = self.call("GET", f"/api/questions/{fresh}")
        self.assertEqual((page["hidden"], page["reveal"]), ("not_tried", None))
        self.assertIn("set", self.call("POST", f"/api/questions/{miss['question_id']}/like", {"request": "like"}))
        self.call("POST", "/api/scores", {"date": "2026-12-01", "name": "PP1", "total": 900}, want=400)
        self.assertEqual(self.call("POST", "/api/scores", {"date": "2026-12-01", "name": "PP1", "total": 312})["total"], 312)
        with zipfile.ZipFile(io.BytesIO(self.call("GET", "/api/export"))) as z:
            self.assertEqual({"answers.csv", "words.csv", "notes.csv", "scores.csv", "smudge.db"}, set(z.namelist()))

    def test_a_due_redo_gives_nothing_away(self):
        """Audit 5: right once, missed later, and the old right pick came back with "withheld"."""
        self.begin()
        old = datetime.now(timezone.utc) - timedelta(days=9)
        with sets.opened(self.store, old) as rec:
            s = sets.start(rec, intent="new", scope="quant", n=1)
            qid = s["cards"][0]["question"]["id"]
            sets.answer(rec, s["id"], pos=0, given="B")
        with sets.opened(self.store, old + timedelta(days=3)) as rec:
            s = sets.start(rec, intent="pick", ids=[qid])
            sets.answer(rec, s["id"], pos=0, given="C")
        page = self.call("GET", f"/api/questions/{qid}")
        self.assertEqual((page["hidden"], page["reveal"], [h["given"] for h in page["history"]]), ("redo_due", None, [None, None]))
        self.assertNotIn("given", json.dumps(tools.read(self.store, qid)))
        self.assertIn("Hidden", tools.read(self.store, qid)["key"])

    def test_the_tutor_is_off_while_the_clock_runs(self):
        self.begin()
        s = self.call("POST", "/api/sections", {"section": "quant", "request": "x"})
        self.call("POST", f"/api/sections/{s['id']}/start")
        with self.assertRaises(ApiError) as e:
            tools.search(self.store, "a")
        self.assertEqual(e.exception.code, "timed")
        qid = s["cards"][0]["question"]["id"]
        self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": 0, "given": "A", "seconds": 9, "request": "q"})
        self.assertIsNone(self.call("GET", f"/api/questions/{qid}")["reveal"])
        self.assertEqual(self.call("GET", "/api/today")["main"]["kind"], "continue")
        self.call("POST", f"/api/sections/{s['id']}/finish", {"blind": True})
        self.assertIsNone(self.call("GET", f"/api/questions/{qid}")["reveal"])
        done = self.call("POST", f"/api/sections/{s['id']}/finish", {"blind": False})
        self.assertEqual((done["cards"][0]["correct"], done["cards"][0]["reveal"]["key"]), (False, "B"))

    def test_sample_student_and_back(self):
        self.begin()
        s = self.call("POST", "/api/sample", {"on": True})
        self.assertTrue(s["sample"])
        self.assertGreater(self.call("GET", "/api/progress")["answered"], 200)
        self.assertIsNotNone(self.call("GET", "/api/progress")["misses_a_test"])
        s = self.call("POST", "/api/sample", {"on": False})
        self.assertEqual((s["sample"], self.call("GET", "/api/progress")["answered"]), (False, 0))

    def test_words_and_notes(self):
        self.begin()
        r = self.call("POST", "/api/words", {"words": [{"word": "Laconic", "meaning": "using few words"}, "terse"], "list": "Quiz 6"})
        self.assertEqual((r["added"], self.call("POST", "/api/words", {"words": ["laconic"]})["already"]), (2, 1))
        wid = r["words"][0]["id"]
        g = self.call("POST", f"/api/words/{wid.replace(':', '%3A')}/grade", {"grade": "good", "request": "g"})
        self.assertEqual((g["state"], self.call("GET", "/api/words?state=learning")["total"]), ("learning", 1))
        n = self.call("POST", "/api/notes", {"text": "Slow down", "topic": "quant.algebra"})
        self.assertEqual(self.call("GET", "/api/notes?scope=quant")["notes"][0]["id"], n["id"])
        self.call("DELETE", f"/api/notes/{n['id']}")
        self.assertEqual(self.call("GET", "/api/notes")["notes"], [])
        f = self.call("POST", "/api/feedback", {"kind": "app", "text": "Too small"})
        self.assertIn("issues/new?title=Too+small", f["issue_url"])


class Import(Http):
    bank = 0
    MESSY = ("\ufeffMy results, exported\nDate;Question Type;Result;My answer;Time Spent;Level\n12/20/2026 3:00 PM;Algebra;Wrong;B;1:42;5\n12/20/2026 3:04 PM;Reading comprehension;Right;A;95;1\n"
             "13/40/2026;Algebra;Right;;;\n12/20/2026;Juggling;Right;;;\n12/19/2026;Geometry;maybe;;;\n12/19/2026;Geometry;✓;;2m 5s;hard\n")

    def test_a_messy_file(self):
        """Audit 12: a BOM, a title line, semicolons, US dates, difficulty 5, human names. Good rows go in, unclear ones are listed."""
        self.begin("site", site="Somewhere")
        self.assertEqual(self.call("GET", "/api/today")["main"]["kind"], "import")
        d = self.call("POST", "/api/imports", {"name": "log.csv", "text": self.MESSY})
        self.assertEqual((d["rows"], d["ready"], d["missed"], sorted((u["row"], u["field"]) for u in d["unclear"])), (6, 3, 1, [(3, "at"), (4, "type"), (5, "correct")]))
        m = d["mapping"]
        m["values"]["type"]["Juggling"] = "quant.word_problems"
        self.assertEqual(self.call("POST", f"/api/imports/{d['id']}/check", {"mapping": m})["ready"], 4)
        self.assertEqual(self.call("POST", f"/api/imports/{d['id']}/save", {"mapping": m})["added"], 4)
        with self.store.connect() as con:
            a = con.execute("SELECT a.*, q.difficulty FROM answers a JOIN questions q ON q.id = a.question_id WHERE correct = 0").fetchone()
        self.assertEqual((a["answered_at"], a["seconds"], a["difficulty"]), ("2026-12-20T21:00:00+00:00", 102, 4))
        again = self.call("POST", "/api/imports", {"name": "log.csv", "text": self.MESSY})
        self.assertEqual((again["ready"], again["already"]), (0, 4))              # Juggling was matched by hand once, and that is remembered
        self.call("DELETE", f"/api/imports/{d['id']}")
        self.assertEqual(self.call("GET", "/api/progress")["answered"], 0)

    def test_a_logged_miss_keeps_its_note(self):
        """Audit 9."""
        self.begin("site")
        self.assertEqual(self.call("POST", "/api/log", {"answers": [{"site": "S", "scope": "quant.algebra", "correct": False, "note": "sign error"}]})["missed"], 1)
        r = self.call("GET", "/api/review?state=all")
        self.assertEqual((r["misses"][0]["note"], r["misses"][0]["playable"], r["elsewhere"]), ("sign error", False, 1))
        self.assertIsNone(self.call("GET", "/api/progress")["misses_a_test"])


class Big(Http):
    def test_ten_thousand_answers_stay_fast(self):
        self.begin()
        rnd, now = random.Random(2), datetime.now(timezone.utc)
        with sets.opened(self.store) as rec:
            types = [t["id"] for t in rec.pack.types]
            rows = [{"site": "S", "scope": rnd.choice(types), "correct": rnd.random() < .7, "seconds": 90, "at": (now - timedelta(minutes=12 * k)).isoformat(), "timed": k % 3 == 0} for k in range(10_000)]
            t = time.perf_counter()
            for k in range(0, 10_000, 5000):
                importer.log(rec, rows[k:k + 5000])
            self.assertLess(time.perf_counter() - t, 5)
        slow = {}
        for path in ("today", "practice", "progress", "review", "plan"):
            best = min(self.timed(path) for _ in range(3))
            slow[path] = round(best * 1000)
        print("ms at 10,000 answers:", slow)
        self.assertLess(slow["today"], 250)         # under 100 on a laptop; room for a slow CI machine

    def timed(self, path):
        t = time.perf_counter()
        self.call("GET", f"/api/{path}")
        return time.perf_counter() - t


class Memory(unittest.TestCase):
    def test_known_takes_days_not_taps(self):
        now, st = datetime(2026, 1, 1, tzinfo=timezone.utc), None
        for _ in range(6):
            st = fsrs.review(st, "good", now)
        self.assertEqual(fsrs.status(st), "learning")
        for _ in range(3):
            now = datetime.fromisoformat(st["due"]) + timedelta(hours=1)
            st = fsrs.review(st, "good", now)
        self.assertEqual(fsrs.status(st), "known")
        self.assertGreater(datetime.fromisoformat(st["due"]) - now, timedelta(days=7))
        st = fsrs.review(st, "again", now + timedelta(days=30))
        self.assertEqual((fsrs.status(st), st["due"]), ("learning", (now + timedelta(days=30)).isoformat(timespec="seconds")))

    def test_first_intervals_match_the_published_weights(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertAlmostEqual(fsrs.review(None, "good", now)["s"], 3.173)
        self.assertAlmostEqual(fsrs.interval(3.173), 3.173, places=6)       # at 90% recall the interval is the stability


if __name__ == "__main__":
    unittest.main()
