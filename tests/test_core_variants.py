"""New numbers in a known template are their own button: written when dealt, labelled as met, never called new."""
import tempfile
import unittest
from pathlib import Path

from smudge import sets
from smudge.store import Store

try:
    from smudge import quant
except ImportError:
    quant = None


@unittest.skipUnless(quant, "the quant templates are not importable")
class Variants(unittest.TestCase):
    def test_numbers_change_and_the_count_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp))
            store.set_profile("gre")
            with store.transaction() as con:
                for it in quant.make("gre", "quant.algebra", 3):
                    store.put_item(con, it)
            with sets.opened(store) as rec:
                s = sets.start(rec, intent="new", scope="quant.algebra", n=10)
                self.assertEqual(len(s["cards"]), 3)
                for c in s["cards"]:
                    sets.give_up(rec, s["id"], c["pos"])
                old = {c["question"]["id"] for c in s["cards"]}
                bank = sets.bank_of(rec)
                self.assertEqual((bank.count("quant.algebra"), bank.count("quant.algebra", "variant"), bank.counts()["quant.algebra"]["variant"]), (0, 3, 3))
                for _ in range(2):
                    v = sets.start(rec, intent="variant", scope="quant.algebra", n=10)
                    ids = {c["question"]["id"] for c in v["cards"]}
                    self.assertEqual((len(ids), ids & old, all(c["met"] for c in v["cards"])), (3, set(), True))
                    for c in v["cards"]:
                        sets.give_up(rec, v["id"], c["pos"])
                    old |= ids


if __name__ == "__main__":
    unittest.main()
