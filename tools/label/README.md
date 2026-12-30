# Sub-type labels

Gives every question one sub-type from `src/smudge/data/exams/<exam>/subtypes.<section>.json`. It is not part of the installed package.

```sh
PACKS="src/smudge/data/bank/lsat/*.json"
python3 tools/label/label.py run --out /tmp/labels $PACKS      # labels, agreement, and what is still open
python3 tools/label/label.py write --out /tmp/labels $PACKS    # puts them into the packs and changes nothing else
```

You need `claude`, `codex` and `agy` installed and signed in. Questions that already have a sub-type are skipped; `--all` includes them. `--type lr.weaken` does one type. Running again reuses saved replies.

1. Claude and GPT each label every question without seeing the other's labels. They read the question, the key, the explanation and the meaning (`about`) of each sub-type.
2. Agreement and Cohen's kappa are worked out before anything is settled. Kappa is agreement beyond chance: 0 is chance, 1 is perfect. The figure for all types averages chance within each type.
3. Gemini labels the questions they split on, also blind. Two votes out of three win.
4. A person rules on the rest in a file for `--settle`. Ours is `settled.json`.

LSAT weaken, strengthen, evaluate and assumption questions are sorted by what the right answer does. GRE text completion with more than one blank is sorted by the number of blanks, so nobody has to judge it and it is not in the table.

Below about 80% agreement, change the meanings or the sub-types, not the labels, and run that type again.

## Results, 22 December 2026

Agreement of the two blind passes on the bank, before anything was settled:

| Exam | Type | Questions | First run | Kappa | Final scheme | Kappa |
|---|---|---|---|---|---|---|
| gmat | di.msr | 18 | 94% | 0.90 | 94% | 0.90 |
| gmat | di.two_part | 5 | 100% | 1.00 | 100% | 1.00 |
| lsat | lr.evaluate | 21 | 95% | 0.93 | 95% | 0.93 |
| lsat | lr.flaw | 36 | 75% | 0.68 | 83% | 0.77 |
| lsat | lr.main_conclusion | 21 | 95% | 0.92 | 95% | 0.92 |
| lsat | lr.method_role | 23 | 100% | 1.00 | 100% | 1.00 |
| lsat | lr.must_be_true | 30 | 90% | 0.84 | 90% | 0.84 |
| lsat | lr.necessary_assumption | 29 | 93% | 0.89 | 93% | 0.89 |
| lsat | lr.parallel | 22 | 100% | 1.00 | 100% | 1.00 |
| lsat | lr.point_at_issue | 21 | 100% | 1.00 | 100% | 1.00 |
| lsat | lr.principle | 21 | 86% | 0.77 | 100% | 1.00 |
| lsat | lr.resolve_paradox | 21 | 86% | 0.78 | 86% | 0.78 |
| lsat | lr.strengthen | 32 | 81% | 0.55 | 81% | 0.68 |
| lsat | lr.sufficient_assumption | 28 | 86% | 0.77 | 86% | 0.77 |
| lsat | lr.weaken | 31 | 87% | 0.83 | 87% | 0.83 |
| lsat | rc.author_attitude | 15 | 73% | 0.19 | 87% | 0.71 |
| lsat | rc.comparative | 15 | 93% | 0.89 | 100% | 1.00 |
| lsat | rc.detail | 16 | 100% | 1.00 | 100% | 1.00 |
| lsat | rc.function_structure | 21 | 100% | 1.00 | 100% | 1.00 |
| lsat | rc.inference | 46 | 91% | 0.88 | 93% | 0.91 |
| lsat | rc.main_point | 18 | 100% | 1.00 | 100% | 1.00 |
| gre | verbal.rc | 94 | 87% | 0.84 | 87% | 0.84 |
| gre | verbal.se | 100 | 85% | 0.76 | 89% | 0.82 |
| gre | verbal.tc_multi | 85 | 79% | 0.65 | counted | - |
| gre | verbal.tc_single | 45 | 73% | 0.59 | 84% | 0.72 |
| all | all | 814 | 87% | 0.80 | 91% | 0.86 |

- The first run used the scheme as first written. Then six types were changed: `lr.flaw` and `lr.principle` (clearer meanings), `lr.strengthen` (gained `clue`), `rc.author_attitude` (`mixed` and `one_side` in place of `tone` and `view`), `verbal.tc_single` and `verbal.se` (clearer meanings). `verbal.tc_multi` became `two` and `three` blanks.
- The final scheme was tuned on these same questions, so its figures flatter it a little. Rows for `rc.comparative` and `rc.inference` moved only because a sheet was asked again.
- The final total also covers 24 GMAT questions whose sub-type was already set (753 judged). On those, the labels were compared but not changed.
- 66 splits in the final run: 58 settled by the third vote, 8 by hand (`settled.json`).
- 89 new questions, all types together: 97% and 0.93. Later that day, 55 of them were rewritten and 22 dropped because their choices gave the answer away (`tools/gate/README.md`). The 67 that are left were labelled again: 93% and 0.86. `results.json` has their first labels; the packs have the last ones.

`results.json` has every vote, by question id, with no question text.
