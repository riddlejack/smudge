# An exam as data

A folder, `src/smudge/data/exams/<id>/` (ours) or `~/.smudge/exams/<id>/` (added by the student). `smudge check-exam FOLDER` checks it. Nothing about an exam is written anywhere else: a page that needs a fact reads it from here.

| File | Holds |
|---|---|
| `exam.json` | Sections, timing, scale, and what the picker says |
| `types.json` | `{"types": [{id, section, name, test_weight, multi_part?}]}`: the official outline areas |
| `subtypes.<section>.json` | `{type id: [{id, name}]}`: the topics under each area |
| `causes.json` | Why a question is missed: `{stages, causes: [{id, label, stage, sections, description}]}` |
| `sources.md` | The official page behind every number, with the day it was read |
| `moved.json` | Only when a topic was renamed, split or merged: `{"old.topic": "new.topic", "old.topic.sub": "new.topic.sub"}` |

A **section** is a part of the test with its own clock. An exam with one clock has one section, and its outline areas are types. Parts booked and passed on separate days (CPA parts, FINRA exams, CFA levels) are separate exams with the same `family`.

A type's `id` is its section, one dot and a name: `quant.algebra`. The checker refuses anything else, because topic addresses are built from it.

**When a topic's id changes**, write a line in `moved.json` for the old topic and one for each old sub-topic. Old answers, sets, notes and saved import matches then follow it at the next start (`moved.py`). Question ids never change.

- A sub-topic's line is read before its topic's line. A sub-topic without a line goes where its topic goes, and loses its sub-topic.
- A sub-topic that was split goes to a bare topic, its own or another: `"mbe.torts.negligence": "mbe.torts"`. The answer keeps counting for the topic and has no sub-topic. Do this whenever the old row cannot say which half it was.
- A topic that was split still needs one line. It is where an old answer with no sub-topic lands, and nobody can tell which half it was. Choose that place on purpose and say why in `sources.md`.
- A line is refused when its old id is still in use or its new id is not in `types.json` or `subtypes.*.json`. If a topic moves twice, change the old line to the newest place.

`test_weight` is the expected number of scored questions per test. When the official outline gives a range of percents, use the middle of each range, scaled to add up to the section's `scored_questions_per_test`, and write the range itself in `sources.md` and in the type's `share`, such as `"15-20%"`.

## exam.json

`id` (the folder's name), `name` (short: "CPA FAR"), `full_name`, `scale`, `sections`, `test_day_timer`, `difficulty_levels`, `hard_level_min`, `sitting_gap_minutes` as in the first five, plus:

| Field | Rule |
|---|---|
| `group` | One of `exams.GROUPS`. The picker's heading |
| `family` | `{id, name, order}`, when several exams belong together |
| `aliases` | Other things people type to find it: `["securities industry essentials", "finra"]` |
| `status` | `ready` (a full bank), `starter` (a checked starting set), `outline` (no questions of ours) |
| `edition` | `{year, checked, from?, until?, next?}`. `year` is the version these facts are for ("2027"), `checked` the day they were read, `next` one sentence on a change already announced |
| `body` | `{name, url}`: who runs the exam |
| `links` | Official practice: `[{name, what, url, free, account?, sections?}]`, best first. `sections`: how many whole timed sections it holds, counted on its page. The plan sends a student to that many and no more, so leave it out for sample questions and outlines |
| `question_formats` | `[{name, share?, here: "yes"\|"partly"\|"no", note?}]`: every format the real test uses, and whether it can be practised here. Say plainly what is not here |
| `missing` | What a real candidate would find missing here, in short plain sentences |
| `know` | `[{text, url, read}]`: up to four things about the test that change what someone does, one short sentence each, with the page where its makers say so and the day it was read (YYYY-MM-DD). Shown under "Good to know" on `/about` |
| `last_week` | One short thing to do in the week of the test, such as "Read the ethics cards again". The study plan names it |
| `start` | Topic ids a beginner should meet first, best first. The first one with a lesson then leads their first day. Left out: a short mixed set leads, and the topic asked most is offered under it |
| `knowledge` | `true` when questions test learned facts, not only reading and reasoning. The gate then hides the whole question in its giveaway check |
| `scale` | `kind`: `points` (needs `min`, `max`, and `pass` if there is a passing score), `pass_fail`, or `none`. `unit`: the words after a number. `shown`: one sentence on how a result is reported and what this app may honestly say from it. `scored_questions` |
| `own` | Only on an exam a student added: `{made_by, at, from, checked_by?}` |

Section fields: `id, name, short, scored_sections, questions_per_section, scored_questions_per_test, minutes, seconds_per_question, blocks, tools`. `seconds_per_question` is minutes over all questions shown, unless simulations share the clock: then say in `sources.md` how it was worked out. A section may have `unlike`: plain sentences on what its timed section here cannot copy, such as the second module that adapts. A block of simulations has `"form": true`: it deals only `form` questions, and the section's other blocks deal none.

## Timed sections and full tests

A timed section copies a **block**: its `questions`, `minutes` and `shape`. Write the maker's page for each number in `sources.md`, and say there which ones are counted in released tests or are our own judgment. The checker refuses parts that cannot add up to `questions`. `python scripts/print_shapes.py <exam>` prints dealt sections beside the real ones.

`shape` is `{says, order, sets?, parts}`.

- `says`: what the real section holds, in one plain sentence. The page shows it before the clock starts.
- `order`: `mixed` (none), `easy_first`, `listed` (part after part), `first` (the first part, then no order), `blocks` (each part in one run, passages anywhere).
- `sets`: `[least, most]` passages in all.
- `parts`: a question belongs to the first part it fits. Each has a `name` and either `sets` with `each` (how many passages, and how many questions on one) or `questions`, always `[least, most]`. It is chosen by `types`, `kinds` or `not_kinds` (`prose`, `paired`, `tabs`), `formats` or `not_formats` (`one`, `many`, `number`, `blanks`, `comparison`), or `genres` (what a passage's title opens with, before a colon). `near` is the size of a passage taken only when the real sizes would fill under half a section. `by_topic` keeps sub-topics in the order of `subtypes`.

A passage is dealt whole or not at all. Too few left: the section is shorter, at the same pace, and says so.

`full_test` is `{order, parts, breaks, says}`. `sims_share` (optional) is the simulations' part of the real score, such as `0.5`: the result then weighs the two halves. A part is `{section}`, or `{section: [two or more], unscored: true}` for one of either kind that does not count; the student learns which after the last section. The k-th use of a section takes its k-th block. `order` is `fixed`, `any` (the real one deals it, so ours does) or `chosen` (the candidate picks). `breaks` are `{after, minutes}`. A form that starts later has its own in `formats`.

## Which exams are offered

`src/smudge/data/shown.json` lists the built-in exams a new student sees. The rest stay in the app, still work for anyone who has begun one, and come back by adding their id to that list.
