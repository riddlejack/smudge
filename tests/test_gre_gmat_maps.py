"""The GRE and GMAT maps: every topic the app ever shipped still leads somewhere, and no topic is left without questions, a lesson or cards."""
from __future__ import annotations

import json
import unittest
from collections import Counter

from smudge.bank import BANK_DIR
from smudge.exams import load_exam
from smudge.moved import read
from smudge.ways import pack_of

SHIPPED = {  # the topic ids of December 2026, before the maps were redrawn. Answers in people's records use them
    "gre": """quant.arithmetic quant.algebra quant.geometry quant.data_analysis quant.word_problems verbal.rc verbal.tc_single verbal.tc_multi verbal.se quant.arithmetic.percents quant.arithmetic.divisibility quant.arithmetic.exponents quant.arithmetic.fractions quant.arithmetic.number_properties quant.algebra.inequalities quant.algebra.linear_equations quant.algebra.quadratics quant.algebra.functions quant.algebra.sequences quant.word_problems.rates quant.word_problems.mixtures quant.word_problems.work quant.word_problems.sets quant.word_problems.profit quant.geometry.triangles quant.geometry.circles quant.geometry.lines_angles quant.geometry.coordinate quant.geometry.solids quant.geometry.polygons quant.data_analysis.averages quant.data_analysis.counting quant.data_analysis.probability quant.data_analysis.data_interpretation quant.data_analysis.distributions verbal.tc_single.same verbal.tc_single.contrast verbal.tc_single.cause verbal.tc_multi.two verbal.tc_multi.three verbal.se.same verbal.se.contrast verbal.se.cause verbal.rc.main_idea verbal.rc.detail verbal.rc.inference verbal.rc.function verbal.rc.argument verbal.rc.sentence""".split(),
    "gmat": """quant.arithmetic_number quant.algebra quant.word_rates quant.counting_prob verbal.cr_assumption verbal.cr_inference verbal.rc di.data_sufficiency di.two_part di.msr di.table_graph quant.arithmetic_number.digits quant.arithmetic_number.divisibility quant.arithmetic_number.percents quant.arithmetic_number.number_properties quant.arithmetic_number.exponents quant.arithmetic_number.fractions_ratios quant.algebra.quadratics quant.algebra.functions quant.algebra.sequences quant.algebra.inequalities quant.algebra.equations quant.word_rates.rates quant.word_rates.work quant.word_rates.ratios quant.word_rates.mixtures quant.word_rates.interest quant.word_rates.profit quant.counting_prob.counting quant.counting_prob.probability quant.counting_prob.statistics verbal.cr_assumption.weaken verbal.cr_assumption.strengthen verbal.cr_assumption.assumption verbal.cr_assumption.flaw verbal.cr_inference.inference verbal.cr_inference.evaluate verbal.cr_inference.explain verbal.cr_inference.boldface verbal.rc.main_idea verbal.rc.detail verbal.rc.inference verbal.rc.purpose verbal.rc.application di.data_sufficiency.algebra di.data_sufficiency.number_properties di.data_sufficiency.word_problems di.two_part.algebra di.two_part.logic di.table_graph.tables di.table_graph.graphs di.msr.look_up di.msr.rules di.msr.infer""".split(),
}


def topics(exam: str) -> dict[str, list[str]]:
    return {t["id"]: [f"{t['id']}.{s['id']}" for s in t.get("subtypes") or []] for t in load_exam(exam).types}


class Maps(unittest.TestCase):
    def test_every_topic_we_shipped_is_live_or_moved_to_a_live_one(self):
        for exam, old in SHIPPED.items():
            live = topics(exam)
            live = set(live) | {s for v in live.values() for s in v}
            to = read(load_exam(exam))
            for t in old:
                self.assertIn(to.get(t, t), live, f"{exam}: {t}")

    def test_no_topic_is_empty(self):
        for exam in SHIPPED:
            items = [i for f in (BANK_DIR / exam).glob("*.json") for i in json.loads(f.read_text(encoding="utf-8")).get("items") or []]
            n = Counter(i["type"] for i in items) + Counter(f"{i['type']}.{i['subtype']}" for i in items if i.get("subtype"))
            study = pack_of(exam)
            for t, subs in topics(exam).items():
                self.assertGreaterEqual(n[t], 25, f"{exam}: {t}")
                self.assertTrue(any(x["scope"] == t for x in study["lessons"]), f"{exam}: no lesson for {t}")
                if t.startswith("quant"):
                    self.assertTrue(any(c["scope"].startswith(t) for c in study["cards"]), f"{exam}: no cards for {t}")
                for s in subs:
                    self.assertGreaterEqual(n[s], 3, f"{exam}: {s}")
                    if s.startswith("quant"):                       # reading and argument kinds have cards only where there is a fact to learn
                        self.assertTrue(any(c["scope"] == s for c in study["cards"]), f"{exam}: no card for {s}")


if __name__ == "__main__":
    unittest.main()
