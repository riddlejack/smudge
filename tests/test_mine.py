"""A student's own changes: drafted, tried, kept, undone, and kept from doing harm."""
import tempfile
import unittest
from pathlib import Path

from smudge import mine, tools
from smudge.api.http import ApiError
from smudge.store import Store


class Mine(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.store = Store(Path(d.name))

    def test_nothing_runs_until_it_is_tried_and_undo_takes_it_away(self):
        c = tools.change(self.store, "Hide the date", css="h1 + p { display: none }")["change"]
        self.assertEqual(mine.live(self.store), [])
        mine.move(self.store, c, "trying")
        self.assertIn("display: none", mine.css(self.store))
        mine.move(self.store, c, "kept")
        mine.move(self.store, c, "undone")
        self.assertNotIn("display: none", mine.css(self.store))

    def test_an_ask_with_no_code_gets_the_map(self):
        got = tools.change(self.store, "A countdown")
        self.assertIn("days_left", got["map"])
        self.assertEqual(mine.every(self.store), [])

    def test_a_better_version_takes_the_place_of_the_one_it_replaces(self):
        a = tools.change(self.store, "One", js="1")["change"]
        mine.move(self.store, a, "trying")
        mine.move(self.store, a, "kept")
        b = tools.change(self.store, "Two", js="2", replaces=a)["change"]
        mine.move(self.store, b, "trying")
        self.assertEqual([v["id"] for v in mine.live(self.store)], [b])
        mine.move(self.store, b, "undone")
        self.assertEqual([v["id"] for v in mine.live(self.store)], [a])

    def test_each_script_is_served_alone_so_a_broken_one_stops_no_other(self):
        ids = []
        for js in ("const a = ;", "document.title"):
            ids.append(tools.change(self.store, "x", js=js)["change"])
            mine.move(self.store, ids[-1], "trying")
            mine.move(self.store, ids[-1], "kept")
        self.assertNotIn("const a = ;", mine.js(self.store, ids[1]))
        self.assertEqual(mine.js(self.store, "nope"), "")

    def test_a_change_may_not_save_or_reach_out(self):
        for js in ("eval('1')", "new XMLHttpRequest()", "document.cookie", "window.fetch('/api/x')", "new WebSocket('ws://x')", "import('x')"):
            with self.assertRaises(ApiError, msg=js):
                tools.change(self.store, "x", js=js)


if __name__ == "__main__":
    unittest.main()
