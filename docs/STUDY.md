# Study packs

What the ways to study are made of: cards, quick rounds and guided lessons. One file a test: `src/smudge/data/exams/<id>/study.json`. A test without one still has practice, timed sets and the tutor.

```sh
python -m smudge.ways check lsat      # exit 1 on any error. No name: every test
python -m smudge.ways count
```

```json
{
  "format": 1,
  "ways": {"lr.weaken": ["lesson", "spot", "tutor"]},
  "cards": [{"id": "lsat-flaw-causal", "scope": "lr.flaw.causal", "kind": "pattern", "front": "…", "back": "…", "example": "…"}],
  "spots": [{"scope": "lr.weaken", "ask": "What would hurt this argument?", "items": [{"id": "lsat-spot-weaken-01", "text": "…", "answer": "other_cause", "why": "…"}]}],
  "lessons": [{"scope": "lr.weaken", "idea": "…", "steps": ["Find the conclusion", "Find the evidence", "Name the gap", "Pick what hits the gap"],
    "worked": {"question": "lsat-wkn-01", "steps": ["…", "…", "…", "…"]},
    "faded": [{"question": "lsat-wkn-02", "steps": [{"ask": "…", "options": ["…", "…", "…"], "answer": 0, "say": "…"}]}]}]
}
```

| Part | Rule |
|---|---|
| `ways` | Two or three for every topic, best first: `cards`, `lesson`, `spot`, `tutor`, `timed`. Facts and formulas: cards. Procedures: a lesson. Look-alikes: quick rounds. Ideas to explain back: the tutor. A way that needs content must have it |
| `cards` | `scope` is a topic or sub-topic. `kind`: `rule`, `formula`, `pattern` or `trap`. The front asks for one thing that can be recalled before turning it over. The back is short. `example` is optional |
| `spots` | One set for a topic, and one for any of its sub-topics. A topic's `answer` is a sub-type id of that topic, or the set has its own `options: [{id, name}]`. A sub-topic's set always needs its own `options`, 2 to 7. Each text is read in a few seconds. Exactly one option is right. `why` is one sentence |
| `lessons` | One for a topic, and one for any of its sub-topics (see below). `steps` is the method, 3 or 4 short names. `question` is a question in the bank, of the lesson's own topic or sub-topic. `worked.steps` has one paragraph a step. Two in `faded`; each has one entry a step. In the first, the student does only the last step; in the second, all of them. `answer` counts from 0. `alone` is optional: 4 to 10 questions of the lesson's `scope` that the steps really solve, best first, no two of one family. The first three not met are done alone. Give it wherever the topic holds questions the method does not fit, as in maths |

Beside `study.json`, an exam can have `groups.json` (the headings on Practice) and `predict.json` (topics where the choices wait until the student says what they expect).

A card earns its place by holding a fact, a rule, a word or a name worth knowing cold. A tip about how to take the test is not a card.

## Lessons for sub-topics

`scope` in `lessons` and `spots` is a topic (`sie.products`) or a sub-topic (`sie.products.options`). A big topic wants one for each part of it. A small one is fine with one for the whole.

- A sub-topic opens its own lesson. With none, it opens its topic's. With neither, no lesson is offered there.
- A topic may have a lesson for the whole of it, lessons for its sub-topics, or both. Its page lists them: the whole topic's first, then the sub-topics' in the order of `subtypes.<section>.json`. The order in `study.json` does not matter.
- `ways` stays by topic, and its sub-topics follow it. Put `lesson` there when any part of the topic has one.
- No two lessons teach with the same question, or with two of one family, and none lists in `alone` what another teaches with. A lesson must open on questions the student has not met in the last one.
- A sub-topic's lesson takes all its questions from that sub-topic: three to teach with and at least one more to do alone. Six or more is better: a lesson ends with three alone.
- A lesson done stays done when its topic is renamed or split, as long as its `worked` question is the same.

Markdown and TeX as in `docs/ITEMS.md`. Ids are never reused or changed: progress points to them.
