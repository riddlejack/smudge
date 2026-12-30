# Questions as data

A pack is one JSON file: `src/smudge/data/bank/<exam>/<pack>.json`. It loads into the database at start, and again whenever the file changes.

```sh
python -m smudge.bank check src/smudge/data/bank/gre/quant-algebra-1.json   # exit 1 on any error
python -m smudge.bank count                                                    # questions and families per topic
```

```json
{
  "format": 1, "pack": "gre-quant-algebra-1", "exam": "gre", "title": "Algebra 1", "licence": "CC BY 4.0",
  "passages": [], "items": []
}
```

## Item

```json
{
  "id": "gre-alg-parity-0412",
  "exam": "gre", "section": "quant", "type": "quant.algebra", "subtype": "inequalities",
  "skills": ["test negatives"], "difficulty": 2, "difficulty_basis": "guess",
  "response": {"kind": "one"},
  "stem": "If $x^2 < x$, which must be true?",
  "passage": null, "focus": null, "figure": null,
  "choices": [{"id": "A", "text": "$x < 0$"}, {"id": "B", "text": "$0 < x < 1$"}, {"id": "C", "text": "$x > 1$"}],
  "key": "B",
  "explanation": {"key_step": "…", "trap": "…", "full": "…", "per_choice": {"A": "…", "C": "…"}},
  "source": {"name": "Smudge", "licence": "CC BY 4.0", "origin": "original"},
  "key_origin": {"method": "computed", "detail": "Solved exactly, then checked by trying values."},
  "family": "t:gre-alg-parity", "variant": "412"
}
```

| Field | Rule |
|---|---|
| `id` | Lower case letters, digits, dots, dashes. Never reused. Never changed once shipped: answers point to it |
| `type` | An id in `exams/<exam>/types.json`. `section` must be its section |
| `subtype` | Optional. An id in `exams/<exam>/subtypes.<section>.json`: `{"quant.algebra": [{"id": "inequalities", "name": "Inequalities"}]}` |
| `difficulty` | 1 to 4. `difficulty_basis`: `guess`, `model`, `students`, `publisher` |
| `stem`, `text`, `body`, explanations | Markdown with TeX in `$…$`. A dollar sign for money is `\$` |
| `directions` | Optional line above the stem, only when the real test prints one |
| `explanation` | `key_step` and `full` are required. `key_step` and `trap` are one sentence each |
| `explanation.refs` | `[{name, url, read}]`: the primary source each fact was checked in, and the day. Shown after the answer. Needed on any exam with `knowledge: true` when the answer rests on a rule, rate or law |
| `source.rule_year` | Text, such as `"2026"`. Needed when the answer can change with the year: tax amounts, limits, standards, guidelines |
| `source.origin` | `original` (written for the bank), `official` (from the publisher, never in the repo), `generated` (made on the student's computer), `logged` (their record of another site) |
| `key_origin.method` | `computed`, `blind_solves`, `publisher`, `site`, `model`, `student`. `detail` is one line the student reads |
| `family` | `t:<template>` for a template. Leave it out otherwise: the text is hashed. Same family = same idea = not new again |
| `variant` | The seed or number inside a template |

The same question may appear in two exams only when they share a `family` in `exam.json` (the UBE and the NextGen bar), under two ids and with the same answer. Seen in one, it is not new in the other. Fix a fault in both.

## Response kinds

| `kind` | Question | `key` and the student's answer |
|---|---|---|
| `one` | `choices`. `in_passage: true`: each choice is a sentence, word for word, from the passage | `"B"` |
| `many` | `choices`. `pick: 2` for exactly two; leave out for "all that apply" | `["A", "C"]` |
| `number` | Typed. `form`: `decimal` or `fraction` (two boxes). `before` and `after`: `$`, `%` | key `{"value": "3/4", "accept": ["0.75"], "tolerance": 0}`, answer `"0.75"` |
| `blanks` | `slots: [{id, choices}]`, and `{{id}}` in the stem where each goes | `{"i": "A", "ii": "D"}` |
| `grid` | Rows are `slots: [{id, label}]`, columns are `choices` (two-part, yes/no tables) | `{"x": "B", "y": "D"}` |
| `form` | Rows are `slots: [{id, label, choices?, before?, after?}]`. A row with `choices` is a menu, one without is a typed number. For work with several answers, such as a CPA simulation. Documents go in a `tabs` passage | `{"cash": {"value": "4200"}, "side": "B"}` |
| `text` | Written answer. Not graded | none |

All or nothing, as on the real tests. `items.grade()` is the only grader. Equal values match without help: `3/4`, `0.75` and `.750`. Use `accept` for rounded forms a test allows.

## Passage

`{id, exam, kind, title?, body, parts?, figure?, source}`. `kind`: `prose`; `paired` or `tabs` with `parts: [{id, label, body, figure?}]`.
Mark words a question points to as `[these words]{#m1}` and set the item's `focus` to `m1`.

## Figures

The typed specs in `web/src/chatkit/types.ts`. Use `geometry`, `plot`, `chart`, `table`, `numberline` or `venn` before `svg`. `html` is not allowed in packs.

## Word packs

`words` in place of `items`: `{word, pos, meaning, examples: [..], near?: [..], list?, rank?}`. Write the meaning and examples yourself.

## In code

`items.check_item`, `items.grade`, `items.public` (no key), `items.reveal`, `items.family_of`. `Store.put_passage` and `Store.put_item` save one; `Store.get_item` reads one, key included.
