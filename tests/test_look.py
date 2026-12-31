"""What stands out in a whole record. All made up."""
import unittest
from datetime import datetime, timedelta, timezone

from smudge import importer, look, sets, tools
from tests.test_core_reviewed import store_for

NOW = datetime(2026, 9, 1, 15, tzinfo=timezone.utc)


def answers(scope, n, wrong_every, start, seconds=60):
    return [{"scope": scope, "correct": k % wrong_every != 0, "at": (NOW - timedelta(days=start, minutes=2 * (n - k))).isoformat(), "seconds": seconds, "site": "Site", "ref": f"{scope}{start}{k}"} for k in range(n)]


class Look(unittest.TestCase):
    def of(self, rows):
        store = store_for(self, "lsat")
        with sets.opened(store, NOW) as rec:
            importer.log(rec, rows)
        with sets.opened(store, NOW) as rec:
            return look.look(rec), rec.progress(), store

    def test_a_weak_topic_is_found_and_an_even_record_says_nothing(self):
        found, _, store = self.of(answers("lr.flaw", 60, 2, 200) + answers("lr.weaken", 120, 12, 201) + answers("lr.strengthen", 120, 12, 202))
        top = found["findings"][0]
        self.assertEqual((top["kind"], top["weak"], top["wrong"], top["of"], len(top["ids"])), ("topic", True, 30, 60, 30))
        self.assertIn("30 wrong of 60 (50%)", top["says"])
        self.assertLessEqual(len(top["examples"]), 6)
        self.assertNotIn("ids", tools.progress(store, deep=True)["look"]["findings"][0])
        self.assertNotIn("look", tools.progress(store))
        even, _, _ = self.of(answers("lr.flaw", 80, 8, 200) + answers("lr.weaken", 80, 8, 201) + answers("lr.strengthen", 80, 8, 202))
        self.assertEqual([f for f in even["findings"] if f["weak"]], [])

    def test_a_short_record_says_how_many_more(self):
        found, _, _ = self.of(answers("lr.flaw", 10, 2, 3))
        self.assertEqual((found["findings"], found["need"]), ([], 14))

    def test_a_history_that_stopped_months_ago_still_says_what_a_topic_costs(self):
        _, p, _ = self.of(answers("lr.flaw", 40, 2, 200))
        self.assertIsNotNone(next(t for t in p["topics"] if t["scope"] == "lr.flaw")["misses_a_test"])

    def test_the_odds_are_fishers(self):
        self.assertAlmostEqual(look.odds(8, 10, 1, 6), 0.03497, places=4)       # the usual worked example
        self.assertAlmostEqual(look.odds(5, 10, 5, 10), 1.0)
