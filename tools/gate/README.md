# The question gate

For questions where the answer is a matter of reading. Run it before a verbal pack goes into `src/smudge/data/bank/`. It is not part of the installed package.

```sh
python3 tools/gate/gate.py draft.json --official ~/official-tests
```

`draft.json` is a pack (`docs/ITEMS.md`) of any size; `key_origin` may be missing. You need `claude`, `codex` and `agy` installed and signed in. A batch of 20 takes about a minute. `codex` is not asked once 85% of the ChatGPT plan's 5-hour or weekly allowance is used, or when that can't be read, because past 100% it silently spends paid credits. A spare solver takes its place.

Results go to `draft.gate/`:

| File | Holds |
|---|---|
| `accepted.json` | A pack, with `key_origin` filled in. Check it with `python -m smudge.bank check`, then move it to the bank |
| `rejects.json` | A pack too, with `why` per question. Fix the questions and run the gate on this file |
| `report.txt` | What was printed |
| `raw/` | Every sheet and reply. Running again reuses them, so a stopped run costs nothing twice |

Exit code 2 means a batch has to be run again.

## What a question must pass

1. **Shape.** `items.check_item` finds nothing.
2. **Not copied.** No 8 words in a row, and no near match, with the real tests in `--official` (`.pdf`, `.docx`, `.json`, `.jsonl`). PDFs need `pdftotext`. Lines a test maker prints on every question, such as "Quantity A is greater", are left out of the comparison. What is left of a very short question may be under 25 words, and then only the 8-word check applies.
3. **Three blind solvers** from at least two companies, with no key, no tools, and the choices in a new order for each. All three must match the key. None may say that a second choice is defensible or that nothing is right.
4. **No giveaway.** The same solvers see only the question line and the choices. Rejected when all three pick the key and each is at least 80% sure. On an exam with `knowledge: true` they see the choices only: knowing the answer to the question itself is the point there.
5. **Not retold.** The same solvers are asked whether it follows a real published question step by step. Rejected when one can name it.

Every sheet of 20 carries 3 broken questions (`plants.py`): one with two right answers, one with none, one with a wrong key. A solver that misses any of them is asked again, then replaced by a spare. Its votes do not count.

## How far to trust it

Measured on 40 real LSAT and GMAT questions in December 2026, with their real keys:

- The solver rule passed 38 of 40.
- The giveaway rule rejected 1 of 40. "Two of three guess right" would have rejected 33: good models guess real questions from the choices alone about three times in four.
- The solvers recognised 38 of 40 as real. Of 16 real questions reworded or moved to a new topic, GPT and Gemini caught all 16, with no false alarm on 20 rewrites of our own questions. Very new tests may be unknown to them.
- All 15 planted questions were caught by all five models, spares included.

The three solvers can share a wrong belief about a rule or a rate. On a `knowledge` exam check every fact against its primary source first, and put it in `explanation.refs`.

It does not judge whether a question is hard enough, well written or worth asking. A person should still read one in ten.

`python3 tools/gate/test_gate.py` runs the tests without calling a model.

## Do the choices alone give it away?

```sh
python3 tools/gate/choices_only.py run --out /tmp/choices --name mine my-pack.json             # these questions
python3 tools/gate/choices_only.py run --out /tmp/choices --name bank --sample 40 --numbers 30  # a fair sample of the bank
```

This only measures. The gate's own rule is unchanged. Claude, GPT and Gemini each guess twice from the question line and the choices, with the questions and choices in a new order each time. A question is **given away** when at least 5 of the 6 guesses are right. Luck does that to one question in 600 with five choices.

Measured on 22 December 2026, 40 questions an exam, drawn at random by type. Typed answers, data sufficiency, quantitative comparison and "click the sentence" were left out.

| Bank | Given away | 95% range | All guesses right | Chance |
|---|---|---|---|---|
| GMAT | 34 of 40 | 71% to 93% | 90% | 19% |
| LSAT | 30 of 40 | 60% to 86% | 85% | 20% |
| ACT | 27 of 40 | 52% to 80% | 73% | 25% |
| SAT | 22 of 40 | 40% to 69% | 70% | 25% |
| GRE | 13 of 40 | 20% to 48% | 46% | 12% |
| Choices that are numbers, all exams | 6 of 30 | 10% to 37% | 37% | 21% |

Real questions were not put through this check. On an easier one, two of three guesses right, 33 of 40 real LSAT and GMAT questions were guessed.

`choices_only_results.json` has every guess, by question.

A fix that goes too far has a fault of its own. 26 questions were rewritten so that the five choices differed only in their topic. Guessing from the choices stopped working, but matching one word to the conclusion was then enough, so they were dropped. Four were tried once more with every choice on the same topic: all four were guessed 6 times out of 6. When you write new ones, check both.
