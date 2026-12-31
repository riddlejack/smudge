"""python3 tools/gate/test_gate.py. No model is called: a made-up solver answers from the key."""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate  # noqa: E402
import solvers  # noqa: E402
from plants import GIVEAWAY, PLANTS  # noqa: E402
from similar import Official  # noqa: E402
from solvers import SolverError, _json, name_of  # noqa: E402

EX = Path(__file__).resolve().parent / "examples"
GRE, LSAT = (json.loads((EX / f"{x}.json").read_text(encoding="utf-8")) for x in ("gre", "lsat"))
PASSAGES = {p["id"]: p for p in GRE["passages"]}


def letters(item, maps, answer):
    back = {slot: {v: k for k, v in m.items()} for slot, m in maps.items()}
    if isinstance(answer, dict):
        return [f"{s}={back[s][c]}" for s, c in answer.items()]
    return [back[""][c] for c in (answer if isinstance(answer, list) else [answer])]


class Fake:
    """Knows every key and every planted defect. `wrong` changes one solver's row for one question; `broken` and `asleep` name solvers."""

    def __init__(self, wrong=None, broken=(), asleep=()):
        self.wrong, self.broken, self.asleep, self.sheets, self.prompts = wrong or {}, broken, asleep, {}, []

    def sheet(self, *a):
        prompt, rows = self.real(*a)
        self.sheets[prompt] = rows
        return prompt, rows

    def ask(self, who, system, prompt, schema):
        self.prompts.append(prompt)
        if who in self.broken:
            raise SolverError("not signed in")
        out = []
        for n, (item, maps) in self.sheets[prompt].items():
            d = item.get("defect")
            row = {"n": n, "answer": letters(item, maps, item.get("truth") or item["key"]), "none": d == "none", "second": letters(item, maps, item["also"]) if d == "two" else [],
                   "why": "", "sure": 20, "known": False}
            if who in self.asleep:
                row |= {"none": False, "second": []}
            out.append(row | self.wrong.get((who, item["id"]), lambda i, m: {})(item, maps))
        return {"reply": {"answers": out}, "tokens": 10, "seconds": 1, "name": name_of(who)}

    def run(self, data, *extra):
        self.real = gate.sheet
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gate, "ask", self.ask), mock.patch.object(gate, "sheet", self.sheet), contextlib.redirect_stdout(io.StringIO()):
            f = Path(d, "draft.json")
            f.write_text(json.dumps(data))
            code = gate.main([str(f), *extra])
            read = lambda n: json.loads(Path(d, "draft.gate", n).read_text(encoding="utf-8"))
            return code, read("accepted.json"), read("rejects.json"), Path(d, "draft.gate", "report.txt").read_text(encoding="utf-8")


class Sheets(unittest.TestCase):
    def test_a_sheet_never_shows_the_key_or_the_explanation(self):
        for data in (GRE, LSAT):
            for what in gate.SHEETS:
                prompt, _ = gate.sheet(what, data["items"], PASSAGES, "s")
                for i in data["items"]:
                    for secret in (i["id"], i["explanation"]["key_step"], i["explanation"]["full"], i["explanation"]["trap"]):
                        self.assertNotIn(secret, prompt)

    def test_the_guess_sheet_hides_the_passage_the_argument_and_the_sentence(self):
        prompt, _ = gate.sheet("guess", GRE["items"] + LSAT["items"], PASSAGES, "s")
        for hidden in ("Coastal towns", "Orchestra manager", "Tel Ashur list", "ambassador", "composer"):
            self.assertNotIn(hidden, prompt)
        self.assertIn("is an assumption on which the argument depends?", prompt)

    def test_letters_map_back_for_every_kind_and_every_order(self):
        for seed in range(20):
            _, rows = gate.sheet("solve", GRE["items"] + LSAT["items"], PASSAGES, str(seed))
            for item, maps in rows.values():
                got = gate.read_answer(letters(item, maps, item["key"]), item, maps)
                self.assertTrue(gate.grade(item, got)[0], item["id"])
        orders = {tuple(gate.sheet("solve", LSAT["items"][:1], {}, str(s))[1][1][1][""].values()) for s in range(20)}
        self.assertGreater(len(orders), 5)

    def test_answers_written_loosely_are_read_and_nonsense_is_not(self):
        item, maps = GRE["items"][0], {"i": {"A": "A", "B": "B", "C": "C"}, "ii": {"A": "D", "B": "E", "C": "F"}}
        self.assertEqual(gate.read_answer(["Blank i = B", "ii: (B) belie"], item, maps), {"i": "B", "ii": "E"})
        self.assertIsNone(gate.read_answer(["i=B"], item, maps))
        one, m = LSAT["items"][0], {"": dict(zip("ABCDE", "BACDE"))}
        self.assertEqual(gate.read_answer(["A) overlooks the possibility"], one, m), "B")
        self.assertIsNone(gate.read_answer(["None of these"], one, m))
        self.assertEqual(gate.read_seconds(["A", "D"], one, m, "B"), ["D"])

    def test_questions_on_one_passage_stay_in_one_batch(self):
        items = [{"id": str(n), "passage": f"p{n // 7}"} for n in range(35)]
        for b in gate.batches(items, 20):
            self.assertLessEqual(len(b), 20)
            self.assertEqual(len(b) % 7, 0)


class Rule(unittest.TestCase):
    WHO = gate.SOLVERS.split(",")

    def test_good_questions_pass_with_the_solvers_named(self):
        code, ok, no, report = Fake().run(GRE)
        self.assertEqual((code, len(ok["items"]), no["items"]), (0, 4, []))
        k = ok["items"][0]["key_origin"]
        self.assertEqual(k["method"], "blind_solves")
        for word in ("Claude Sonnet", "GPT-6.2 Sol", "Gemini 4 Neon", str(gate.date.today().year)):
            self.assertIn(word, k["detail"])
        self.assertEqual([p["id"] for p in ok["passages"]], ["gate-ex-kelp"])
        self.assertIn("NOT compared", report)

    def test_one_dissent_or_one_second_answer_is_enough_to_reject(self):
        other = {(self.WHO[2], "gate-ex-lsat-1"): lambda i, m: {"answer": letters(i, m, "A")},
                 (self.WHO[1], "gate-ex-lsat-2"): lambda i, m: {"second": letters(i, m, "A"), "why": "Both hold."}}
        _, ok, no, _ = Fake(other).run(LSAT)
        self.assertEqual(ok["items"], [])
        self.assertIn("answered A, the key is B", no["why"]["gate-ex-lsat-1"][0])
        self.assertIn("A is also defensible. Both hold.", no["why"]["gate-ex-lsat-2"][0])

    def test_giveaways_and_retold_questions_are_rejected(self):
        sure = {(w, "gate-ex-lsat-1"): lambda i, m: {"sure": 90} for w in self.WHO}
        sure[self.WHO[1], "gate-ex-lsat-2"] = lambda i, m: {"known": True, "sure": 90, "why": "PrepTest 1"}
        _, ok, no, _ = Fake(sure).run(LSAT)
        self.assertEqual(ok["items"], [])
        self.assertIn("give it away", no["why"]["gate-ex-lsat-1"][0])
        self.assertIn("knows it from a real test", no["why"]["gate-ex-lsat-2"][0])

    def test_a_broken_solver_is_replaced_and_two_companies_remain(self):
        code, ok, _, report = Fake(broken=[self.WHO[2]]).run(LSAT)
        self.assertEqual((code, len(ok["items"])), (0, 2))
        self.assertIn("GPT-6.1 Terra", ok["items"][0]["key_origin"]["detail"])
        self.assertIn("not signed in", report)

    def test_sleeping_solvers_void_the_batch(self):
        everyone = self.WHO + gate.SPARES.split(",")
        code, ok, no, report = Fake(asleep=everyone).run(LSAT)
        self.assertEqual((code, ok["items"]), (2, []))
        self.assertIn("Not checked", no["why"]["gate-ex-lsat-1"][0])
        self.assertIn("missed the planted", report)

    def test_a_malformed_question_never_reaches_a_solver(self):
        bad = json.loads(json.dumps(LSAT))
        bad["items"] = [bad["items"][0] | {"key": "Z"}]
        fake = Fake()
        _, _, no, _ = fake.run(bad)
        self.assertEqual(fake.prompts, [])
        self.assertIn("is not a choice", no["why"]["gate-ex-lsat-1"][0])


class Plants(unittest.TestCase):
    def test_every_style_has_all_three_defects(self):
        self.assertEqual({(p["style"], p["defect"]) for p in PLANTS},
                         {(s, d) for s in ("argument", "passage", "vocabulary", "grammar", "data") for d in ("two", "none", "wrong")})
        self.assertFalse(gate.noticed(PLANTS[0], {"answer": PLANTS[0]["key"], "second": [], "none": False}))
        self.assertTrue(gate.noticed(GIVEAWAY, {"right": True}))


class Similar(unittest.TestCase):
    REAL = ("Marine biologists tagged forty lampreys below the old weir and released them upstream before the spring floods, expecting that most would drift back within days. "
            "Instead nearly all remained above the weir until autumn, which the biologists took as evidence that the structure, not the current, had kept them away.")

    def official(self, d):
        fill = [{"text": f"Unrelated filler number {n} about harvest festivals, tram timetables, violin repair and the price of copper wire in town {n * 7}."} for n in range(60)]
        Path(d, "real.json").write_text(json.dumps([{"text": self.REAL}, *fill]))
        return Official([Path(d)])

    def test_copied_and_reworded_text_is_flagged_and_new_text_is_not(self):
        with tempfile.TemporaryDirectory() as d:
            o = self.official(d)
            self.assertIn("words in a row", o.problems("As noted, forty lampreys below the old weir and released them upstream before anything else.")[0])
            reworded = ("Forty lampreys were tagged by biologists beneath the weir, then set free upstream ahead of floods in spring. The biologists expected the lampreys to drift back soon, "
                        "yet almost all stayed above the weir until the autumn, so the biologists blamed the structure and not the current.")
            self.assertIn("Reads like", o.problems(reworded)[0])
            self.assertEqual(o.problems(LSAT["items"][0]["stem"]), [])

    def test_lines_the_maker_prints_every_time_do_not_count_but_the_rest_does(self):
        fixed = "Quantity A is greater. Quantity B is greater. The two quantities are equal. The relationship cannot be determined from the information given."
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "real.json").write_text(json.dumps([f"A farmer has 40 hens that each lay 5 eggs in a week of seven days. Quantity A Quantity B 200 {fixed}"]))
            o = Official([Path(d)])
            self.assertEqual(o.problems(f"The surface area of a cube is 96. | Quantity A | Quantity B | The volume of the cube | 64 | {fixed}"), [])
            self.assertIn("words in a row", o.problems(f"40 hens that each lay 5 eggs in a week | Quantity A | Quantity B | {fixed}")[0])


class Solvers(unittest.TestCase):
    def test_codex_is_not_asked_when_the_plan_is_nearly_used_up_or_unreadable(self):
        reply = '{"type":"item.completed","item":{"type":"agent_message","text":"{}"}}\n{"type":"turn.completed","usage":{"input_tokens":1}}'
        for plan, runs in ((solvers.CODEX_STOP - 1, 1), (solvers.CODEX_STOP, 0), (100, 0), (ValueError("no answer"), 0)):
            with self.subTest(plan=plan), mock.patch.dict(solvers._plan, clear=True), mock.patch.object(solvers, "_codex_plan", side_effect=[plan]), \
                    mock.patch.object(solvers, "_run", return_value=reply) as run:
                with contextlib.nullcontext() if runs else self.assertRaises(SolverError):
                    solvers.ask("codex:gpt-6.2-sol:medium", "", "", {})
                self.assertEqual(run.call_count, runs)

    def test_names_and_replies(self):
        self.assertEqual([name_of(x) for x in ("codex:gpt-6.2-sol:medium", "claude:claude-sonnet-5-5", "agy:gemini-4-neon:medium", "claude:haiku")],
                         ["GPT-6.2 Sol", "Claude Sonnet 5.5", "Gemini 4 Neon", "Claude Haiku"])
        self.assertEqual(_json('Here:\n```json\n{"answers": []}\n```'), {"answers": []})
        self.assertRaises(SolverError, _json, "I cannot do that")

    def test_no_real_key_or_name_leaves_in_the_ask(self):
        self.assertFalse(re.search(r"\bkey\b", gate.SOLVE + gate.SOLVE_ASK))


if __name__ == "__main__":
    unittest.main()
