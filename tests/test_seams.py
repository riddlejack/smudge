"""Where one part hands over to another."""
import unittest

from tests.test_core_api import Http


class Seams(Http):
    def test_the_first_set_is_dealt_once(self):
        self.begin()
        s = self.call("POST", "/api/sets", {"intent": "first", "request": "a"})
        self.assertTrue(s["cards"])
        t = self.call("GET", "/api/today")                              # they closed it without answering
        first = [x for x in [t["main"], *t["more"]] if x["id"] == "first"]   # second here: a beginner's first step in the GRE is a lesson
        self.assertEqual([x["to"] for x in first], [f"/set/{s['id']}"])
        self.assertNotIn("start", first[0])

    def test_the_first_set_fills_its_time_when_a_section_is_empty(self):
        self.begin()
        both = len(self.call("POST", "/api/sets", {"intent": "first", "request": "a"})["cards"])
        with self.store.transaction() as con:
            con.execute("DELETE FROM cards")
            con.execute("DELETE FROM sets")
            con.execute("UPDATE questions SET retired_at = 'x' WHERE section = 'verbal'")
        one = len(self.call("POST", "/api/sets", {"intent": "first", "request": "b"})["cards"])
        self.assertGreaterEqual(one, both - 2)

    def test_a_saved_import_still_says_how_many_were_missed(self):
        self.begin("site", site="Some site")
        d = self.call("POST", "/api/imports", {"name": "x.csv", "text": "topic,date,result\nAlgebra,2026-12-01,wrong\nAlgebra,2026-12-01,right\nGeometry,2026-12-02,wrong\n"})
        self.assertEqual((d["ready"], d["missed"]), (3, 2))
        saved = self.call("POST", f"/api/imports/{d['id']}/save", {"mapping": d["mapping"]})
        self.assertEqual((saved["state"], saved["added"], saved["missed"], saved["ready"]), ("saved", 3, 2, 0))

    def test_columns_with_strange_headings_are_told_by_what_is_in_them(self):
        self.begin("site")
        d = self.call("POST", "/api/imports", {"name": "x.csv", "text": "Ref,Bucket,Wrapped up,How it went\n4411,Algebra,12/03/2026,Correct\n4412,Geometry,12/14/2026,Incorrect\n"})
        got = d["mapping"]["columns"]
        self.assertEqual((got["type"], got["at"], got["correct"]), ("Bucket", "Wrapped up", "How it went"))
        self.assertEqual((d["ready"], d["waiting"], d["missed"], [a["kind"] for a in d["asks"]]), (0, 2, 1, ["result"]))        # found, but a heading we do not know could be a second try, so it asks
        d = self.call("POST", f"/api/imports/{d['id']}/save", {"mapping": d["mapping"] | {"result": {"column": "How it went", "flip": False}}})
        self.assertEqual((d["added"], d["missed"]), (2, 1))

    def test_today_never_offers_a_set_of_one_when_there_is_more_to_do(self):
        self.begin("own")
        s = self.call("POST", "/api/sets", {"intent": "new", "scope": None, "n": 1, "request": "one"})
        self.call("POST", f"/api/sets/{s['id']}/reveal", {"pos": 0})
        s = self.call("POST", "/api/sets", {"intent": "new", "scope": "verbal.se", "n": 1, "request": "two"})
        key = s["cards"][0]["question"]["response"]
        self.call("POST", f"/api/sets/{s['id']}/answer", {"pos": 0, "given": ["A", "B"] if key["kind"] == "many" else "A", "seconds": 5, "request": "a1"})
        top = self.call("GET", "/api/today")["main"]["start"]["scope"]
        with self.store.transaction() as con:
            keep = con.execute("SELECT id FROM questions WHERE type = ? AND retired_at IS NULL LIMIT 1", (top,)).fetchone()[0]
            con.execute("UPDATE questions SET retired_at = 'x' WHERE type = ? AND id != ?", (top, keep))
        main = self.call("GET", "/api/today")["main"]
        self.assertGreaterEqual(main["start"]["n"], 5, main)


del Http                                                                # so its tests do not run again here

if __name__ == "__main__":
    unittest.main()
