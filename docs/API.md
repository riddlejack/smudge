# HTTP API

Shapes are the TypeScript types in [`web/src/api/types.ts`](../web/src/api/types.ts). Chat shapes are in `web/src/chatkit/types.ts`. Those files are the contract; this page says what each route does.
`python -m smudge.api` lists routes that are not built yet. They answer 501.

## Rules

- JSON in, JSON out, 200. An error is 4xx or 5xx with `{error: {message, fix?, code?, to?, exam?}}`. `message` says what happened, `fix` what to do next, `to` a page to go to and `exam` the exam it belongs to. The page shows both as written.
- Requests from another host or origin get 403. So do background reads by other browser extensions. There is no login: the server only listens on 127.0.0.1.
- `request` is an id the page makes once per tap (`crypto.randomUUID()`). Sending it again returns the first result and changes nothing.
- A `PATCH` changes only the fields it names. `null` clears one.
- `X-Record: own` or `X-Record: sample` says whose record the page is showing. Each request goes to the record it names, so a tab showing the made-up student leaves the others alone. Without it, the server answers from whichever was turned on last.
- Work that takes over a second answers `{job}`. Poll `GET /api/jobs/:id`.
- The key, the explanation and an old pick never leave the server before the question is answered (untimed), before the section and its blind review are done (timed), or while a redo is due.

## State

| Route | Body | Answer |
|---|---|---|
| `GET /api/health` | | `{ok, version}` |
| `GET /api/state` | | `State`. The page asks once at start and after any change to it. `start` is the command that starts the app again: keep it, to show when the server stops answering |
| `POST /api/onboarding` | `{exam, stage, test_date, timezone, site?, goal?, hours?}`; `stage` is `starting`, `own`, `site` or `again` | `State`. Safe to send again |
| `PATCH /api/settings` | any of `Settings` (not `data_dir`) and `Profile` | `State`. Changing `exam` keeps every record. `predict` is null until the student has been asked, once, if they want to say an answer before the choices show |
| `POST /api/sample` | `{on, exam?}` | `State`. Shows a made-up student from a separate file, for the exam named, or goes back. The page does the same when it is opened with `?look=sie` |
| `GET /api/export` | | a zip of the student's records |
| `GET /api/jobs/:id` | | `JobState` |

## Exams

`State.exams` is the picker's list (`ExamRow`; `begun` marks the ones they have studied or set a date for), `State.exam` everything about the active one. Fields are in `docs/EXAMS.md`. Changing `exam` in settings puts the test date and target away and brings back the ones that exam had.

| Route | Body | Answer |
|---|---|---|
| `GET /api/exams` | | `{exams: ExamRow[]}` |
| `GET /api/exams/:id` | | the pack, with `sources` (its sources.md), `counts` (questions per type) and `cards` |
| `POST /api/exams/outline` | `{url}` or `{text}` | `OutlineRead`. Reads it with no AI. Kept in memory until saved |
| `POST /api/exams/outline/file` | raw bytes, `X-Filename` | `OutlineRead`, from a PDF, a web page or text |
| `POST /api/exams/outline/:id/map` | `{name}` | `{job}`, result `{outline: OwnOutline, notes, made_by}`. Their AI reads it. A number the outline does not hold is cleared, and `notes` says so. 409 `no_ai` when none is signed in |
| `POST /api/exams/outline/:id/save` | `{outline, by_ai}` | `ExamRow`. Checked, then kept in their own records |
| `POST /api/exams/:id/write` | `{n, notes?, type?, request}` | For an exam they added, or one of ours that is only an outline. `{job}`, result `Written`. A second AI, or the same one in a fresh chat, solves each question blind; only matches are kept |
| `DELETE /api/exams/:id` | | `{ok}`. Only one they added, and not the active one. Answers stay |

## Today and practice

| Route | Body | Answer |
|---|---|---|
| `GET /api/today` | | `Today` |
| `GET /api/plan` | | `Plan` |
| `GET /api/practice` | | `Practice`. `Topic.new` equals what `POST /api/sets` deals. `Topic.open` is new questions waiting in a set already open. `costs` is up to three topics that cost the most on a test. `learn` is the sub-topic lesson that would save the most, once two are missed there lately |
| `GET /api/tests` | | `{tests: WholeTest[]}`. A section shows its first try; a later run is `again` |
| `POST /api/practice/make` | `{scope, n, request}` | `{job}`, result `{made, scope}`. Checked before it is kept. Labelled `generated` |

Maths: `quant.make(exam, scope, n, avoid, like)` takes families and item ids in `avoid`. Families met give new ideas only; ids met (without families) give new numbers in ideas already met. Fewer than `n` means none are left. `quant.available(exam, scope, avoid)` counts new ideas.

## Topics and ways to study

`Topic.ways` is the two or three that suit a topic, best first, each with where it stands, then any others marked `also`. A lesson or a quick round has the `scope` it opens: the page's own, else its topic's, and on a topic the one to take next. The content is `study.json` (docs/STUDY.md). Cards, quick rounds and lesson steps are kept in `study_tries`, never in `answers`, so they move no rate and close no gap.

| Route | Body | Answer |
|---|---|---|
| `GET /api/topics/:scope` | | `TopicPage`, for a section, topic or sub-topic. `title` is null for a question not met: its text stays unseen. `lessons` lists a topic's lessons when its sub-topics have their own: done, open, and the one to take next. The page is `/practice/<topic>` or `/practice/<topic>/<sub>` |
| `GET /api/ways` | | `{cards: CardCounts, days: [{date, card, spot, step, right}]}`: the last 90 days |
| `GET /api/ways/cards?scope=&n=20` | | `StudyCards`. Due first, then new. `all=1`: every card here |
| `POST /api/ways/cards/:id/grade` | `{grade, ms?, request}` | `StudyCard` |
| `GET /api/ways/spot?scope=` | | `SpotRound`: 12, mixed, missed and slow ones first. Which round: as for a lesson, and `scope` in the answer says. `met` when seen before |
| `POST /api/ways/spot/:id` | `{given, ms, round, request}` | `SpotChecked`. `best` counts rounds of 12 |
| `POST /api/ways/lesson` | `{scope, request}` | `PracticeSet` with `way: "lesson"`: three guided cards (`Card.guide`, on record as helped), then up to three new ones alone. A sub-topic opens its own lesson, else its topic's. A topic with none of its own opens the next one inside it. `scope` in the answer says which. One left open is gone on with |
| `POST /api/sets/:id/step` | `{pos, step, given}` | `Guide`. The first try stands |
| `POST /api/ways/build` | `BuildSet` and `request` | `PracticeSet`. `timed: true` makes a section at the test's pace |
| `POST /api/ways/build/count` | `BuildSet` without `n` | `{n, by}`: exactly what it can deal, and for each topic and sub-topic how many fit the level and the kind asked for |
| `GET /api/ways/test` | | `TestOffer` |
| `POST /api/tests` | `{request}` | `{id}`. A full test of questions never met (`WholeTest.ours`). They leave drills until each section is started. No score. Sections, order and breaks are the exam's `full_test`. 409 when a section cannot be filled with whole passages |
| `DELETE /api/tests/:id` | | `{ok}`. Puts them back. Only before it is started |

`Result` also has `helped`, `alone` and, for a test, `next_part` (with `break`, the minutes the real test gives before it), or `test` (a `WholeTest`) once its last section is done.

## Sets

A set is a list of cards dealt once. Untimed sets check each answer at once. A timed set has a `Section` with a server clock.

| Route | Body | Answer |
|---|---|---|
| `GET /api/sets?open=1` | | `{sets: OpenSet[]}` |
| `POST /api/sets` | `StartSet` | `PracticeSet`. None left: `cards: []`, `id: ""`, and `next` says what is. A step may be `open_test` (real ones in a saved test), `source` (get an official test) or `tutor` (the tutor writes some: unchecked, and not counted) |
| `GET /api/sets/:id` | | `PracticeSet`, with every draft, flag and strike as left. An untimed card not checked yet has `given`, what was typed or picked, with state `shown`, and `seconds` so far. A checked card has `answer_id`; a card answered again in blind review has `blind_given`. A closed set still opens, for looking back |
| `POST /api/sets/:id/shown` | `{pos}` | `{ok}`. Send when a card is on screen for a second. From then it is not new |
| `POST /api/sets/:id/answer` | `SendAnswer` | `Checked`, with `given` as it is on record. Untimed: final, and a second tab gets the first tab's answer back. Running section: may be sent again until time ends. Leave `given` out to save only the time; a blank one clears the answer only with `clear: true`. Blind review: kept apart from the first answer |
| `POST /api/sets/:id/reveal` | `{pos}` | `Reveal`. Gives up on the card. Counts as seen, not as an answer. 409 while timed |
| `PATCH /api/sets/:id/cards/:pos` | `CardPatch` | `{ok}`. `seconds` is time so far: it never goes down and never touches an answer. `given` is a draft, untimed cards only: send it when the set is left or the page is hidden |
| `POST /api/sets/:id/close` | | `Result`. Cards never shown are new again |
| `GET /api/sets/:id/result` | | `Result`. After a first set `today` is the same main row Today shows. For a section, `timed` also has `looked_again`, `fixed` (wrong, then right in blind review) and `rushed` (left blank, or answered with under 2 minutes to go): blame the clock only for those |
| `POST /api/sections` | `StartSection` | `PracticeSet` with `section.state` `ready` |
| `POST /api/sections/:id/start` | | `Section`. The clock starts. Until then the section holds no questions back, and closing it throws it away |
| `POST /api/sections/:id/finish` | `{blind}` | `PracticeSet`. `blind: true` opens blind review, `false` ends it. The server finishes a section whose time is up |

Rules the server keeps: `scope` left out means the whole test. A `variant` set writes new numbers on the spot when every copy of a template has been met. `Topic.make` is null when there is no new idea left to write. An open set holds its unseen cards for a day, then they are new again. A set closes itself when its last card is answered. A timed section never holds part of a passage, nor one already met in part. `section.real` says what the real one holds, and `full` whether this one is as long. A set built with a clock brings passages whole too, so it can be a few under what was asked. A section with fewer than 5 new questions is not dealt (`cards: []`); one that is short keeps the test's pace. Time up opens blind review; a blind review left for a day ends itself. Extra time (`time_factor`) is added when the section is made.

## Review, progress, words

| Route | Body | Answer |
|---|---|---|
| `GET /api/review?state=due&scope=&limit=50&offset=0` | | `Review`. `state`: `due`, `resting`, `prove`, `closed`, `elsewhere`, `all`. `due` and `resting` are misses that can be redone here. `prove`: redone right, which could be memory. `closed`: a different question on the same idea, new and without help, was right on a later day; each such answer closes one miss: the one it was dealt to prove, else the oldest. `elsewhere` is misses from another site, which have no text here: newest first, each with `logged`. They close the same way |
| `GET /api/answers` | | `Everything`: every answer and miss as short rows, without question text or keys. Today, Progress and Review count from it, so any mark on a chart can open what is behind it. Answers in a section that is not finished are left out. The last field of an answer is 1 when it has no day of its own (totals typed in, lists without dates): it counts towards a topic's rate, not towards a day, a week or the plan. A miss's `set` is the open set where its redo, or the new question that would close it, waits |
| `GET /api/answers/named?ids=` | | `{answers: NamedAnswer[]}`, up to 100, in the order asked |
| `POST /api/review/prove` | `{ids, n, request}` | `PracticeSet`: one new question on the idea behind each miss in `ids`, up to `n`; none for a miss made today, since the same day does not count. None left: `cards: []` |
| `GET /api/review/:id` | | `{miss: Miss, page: QuestionPage}` |
| `PATCH /api/review/:id` | `{cause?, note?}` | `Miss` |
| `GET /api/questions/:id` | | `QuestionPage`. 409 `not_met` for a question never shown and in no set |
| `POST /api/questions/:id/like` | `{request}` | `{set}` (a one-card `PracticeSet`) when there is one, else `{job}` whose result is `{set_id}` |
| `GET /api/progress` | | `Progress`. `look` is what stands out in the whole record (`src/smudge/look.py`): each finding compares one kind of question with the student's own other answers and stays only when luck is unlikely. Rates use first looks without help in the last `window_days` (45), and need 10. `recent` is how many of `answered` those are. `needs` says which sections the estimate waits for. A topic has `left` (new ones here), `all` and `months` over the whole record, and `short`: one line when too few are left here to say more or to close the gap, with where the rest are |
| `GET /api/mine` | | `{changes, trying, draft}`: the student's own changes to the app (`src/smudge/mine.py`). `draft` is one the tutor made that is not tried yet |
| `POST /api/mine/page` | `{path, outline}` | `{ok}`. An outline of the open page for the tutor, kept in memory |
| `GET /api/mine/:id` | | One change |
| `POST /api/mine/:id/:do` | | `do` is `try`, `keep` or `undo` |
| `POST /api/scores` | `{date, name, total?, sections?}` | `Score`. Official tests only |
| `DELETE /api/scores/:id` | | `{ok}` |
| `GET /api/words?state=&list=&q=&limit=50&offset=0` | | `Words` |
| `GET /api/words/next?n=20&list=` | | `{words: Word[]}`. Due first, then new |
| `POST /api/words/:id/grade` | `{grade: "again" \| "hard" \| "good", ms?, request}` | `Word` |
| `POST /api/words` | `{words: {word, meaning?, examples?}[], list?}` | `{added, already, words: Word[]}` |
| `PATCH /api/words/:id` | `{meaning?, examples?, list?, hidden?}` | `Word` |

## Notes and feedback

| Route | Body | Answer |
|---|---|---|
| `GET /api/notes?kind=&question_id=&scope=&limit=100` | | `{notes: Note[]}` |
| `POST /api/notes` | `{text, kind?, question_id?, answer_id?, topic?}` | `Note` |
| `PATCH /api/notes/:id` | `{text}` | `Note` |
| `DELETE /api/notes/:id` | | `{ok}` |
| `GET /api/feedback` | | `{feedback: Feedback[]}` |
| `POST /api/feedback` | `{kind, text, question_id?, screen?}` | `Feedback`. Stays here. A question reported as wrong is not dealt again |

## Bringing a record in

| Route | Body | Answer |
|---|---|---|
| `GET /api/sites` | | `PrepSites`: the sites for the active exam with the ways in that their terms allow, and when each last came in. Sites they used that we do not know come last, `listed: false`. |
| `POST /api/sites/key` | | `{key}`: what the browser extension asks for |
| `POST /api/log` | `{answers: LogOne[]}` | `{added, missed, import_id}`. It is listed with the imports, so it can be taken out again |
| `POST /api/log/totals` | `{site, rows: {scope, right, n}[], at?, so_far?, timed?, minutes?}` | `{added, missed, import_id?, lower}`. `so_far`: these are running totals, so only what is new since the last ones is added. `lower` lists topics whose total is under what is here already: nothing is added for those |
| `POST /api/imports/file` | raw bytes, `X-Filename`, `X-Site`, both URI-encoded | `{draft}`, or `{look: true}` for a picture or a PDF we do not know. Reads CSV, TSV, JSON, .xlsx and LawHub's report |
| `POST /api/imports/paste` | `{text, tables?, source?}` | `{draft}`, or `{totals: {topic, scope, right, n}[]}` for the typing form. `tables` is what `connectors/browser/reader.js` found. 409 `terms` when the site forbids copying |
| `GET /api/imports/reader` | | `{name}`: whose AI would read a picture. Null: none is ready |
| `POST /api/imports/look` | raw bytes, as for `file` | `{job}`, result as for `paste`. The student's own AI reads it. The picture is not kept. 409 `terms`, `no_ai`, `timed` |
| `GET /api/imports/:id` | | `ImportDraft` |
| `GET /api/ext/hello` | | `{app}`. For the browser extension: needs `X-Import-Key` |
| `POST /api/ext/results` | `{url, tables}` | `{id}` of a draft. Needs `X-Import-Key`. Only for sites whose terms allow it. The two `/api/ext/` routes are the only ones an extension's origin may call |
| `GET /api/imports` | | `{imports: ImportDraft[]}`, without `sample` rows |
| `POST /api/imports` | `{name, text, source?}` | `ImportDraft` with our best guess at the mapping. Nothing is saved yet. `before` is an import already saved from this file. `words` lists every topic word with its rows and what it was taken for; `sure: false` when it fits topics in two sections, and then it is left out until someone picks. `unclear_rows` is how many rows are not ready; `unclear` is the first 200 reasons. Question text is dropped before the draft is made; `left_behind` counts the cells. `undated`: the rows have no date, so ask for one. `asks` is what has to be answered first: `result` (`missed`, `right`: is that correct?), `key` (a column in the same words as the answers: `mapping.correct_is` says `key` or `mark`), `dates` (which of day and month comes first), `repeat` (a list like one already here), `exam` (made for another test). While it is not empty, `ready` is 0 and `waiting` rows are held back. `left_out` counts every row that does not go in, by reason |
| `POST /api/imports/:id/check` | `{mapping}` | `ImportDraft` |
| `POST /api/imports/:id/save` | `{mapping}` | `ImportDraft`. Good rows go in, unclear ones stay listed, and matches made by hand are remembered for the next file. 409 `confirm` while `asks` is not empty, and nothing is written. `replace: true` reads the import in `before` again with this mapping: its answers keep their ids, notes and days, and one this mapping cannot place stays as it was. `replaced` says how many changed, were added and were kept. In the mapping, `result: {column, flip}` answers the `result` question for that column, `flip: true` when it is the other way round; `dates_sure: true` with `day_first` answers `dates`; `again: true` or `false` answers `repeat`. `columns.wrong` is the second of a "Right" and "Wrong" pair. `values.correct` says what a cell means: `true`, `false` or `skip`, with `""` for the empty cell. `fixed: {at, set}` is the day and the test when the rows have none, and `again: true` says these questions were done a second time |
| `DELETE /api/imports/:id` | | `{ok}`. Takes its answers out again |

## Sources and connect

| Route | Body | Answer |
|---|---|---|
| `GET /api/sources` | | `Sources` for the active exam |
| `POST /api/sources/:id/fetch` | | `{job}`. This computer downloads it from the publisher |
| `POST /api/sources/:id/file` | raw bytes, `X-Filename` URI-encoded | `{job}`. For a file they already have |
| `GET /api/sources/:id/files/:name` | | a picture cut from the official file. Question text points to it as `![words](/api/sources/…)` |
| `DELETE /api/sources/:id` | | `{ok}`. Removes the file and unanswered questions |
| `GET /api/connect` | | `Connect` |
| `GET /api/connect/:client/file` | | a file to open, such as an `.mcpb` |
| `POST /api/connect/chats` | raw bytes, `X-Filename` | `{job}`, result `ChatExport`: what is in the file. Nothing is saved yet. It is held in memory for an hour |
| `POST /api/connect/chats/:id/keep` | `{ids}` | `{job}`, result `{threads, notes}`. Saves only the chats they picked. The same chat from a newer export replaces the old copy |
| `DELETE /api/connect/chats/:id` | | `{ok}`. Takes an import's chats out again |
| `POST /mcp/:token` | JSON-RPC | MCP over HTTP |

## Chat

Under `/api/chat`. Shapes are in `web/src/chatkit/types.ts`, and `src/smudge/chat/README.md` says how the server works. The full list:

| Route | Notes |
|---|---|
| `GET /api/chat/providers` | installed, signed in, models, efforts, default |
| `POST /api/chat/providers/:id/key` | `{key}`, null removes it. For `anthropic`, `openai` and `gemini`. Kept on this computer, never sent back. Answer: that `Provider` |
| `GET /api/chat/skills` | the person's own skills |
| `GET /api/chat/threads` | `Thread[]` |
| `POST /api/chat/threads` | `NewThread`. `about` is `{question_id?, set_id?, scope?}` |
| `GET /api/chat/threads/:id` | `{thread, events}` |
| `PATCH /api/chat/threads/:id` | `ThreadPatch` |
| `POST /api/chat/threads/:id/send` | `{text, attachments, screen?, message_id}`. `screen` is the one line from `useScreen`, with ` (question <id>)` on the end when a question is open |
| `POST /api/chat/threads/:id/stop` | |
| `POST /api/chat/threads/:id/answer` | `{ask_id, value}`. `ask_id` may be the id of a question card (`show`): it is checked here, and the same `show` is sent again with `key`, `explanation` and `picked` |
| `POST /api/chat/threads/:id/retry` | |
| `POST /api/chat/threads/:id/edit` | `{message_id, text, fork?}`. In place, or `fork: true` leaves this chat alone and answers `{thread}` |
| `GET /api/chat/threads/:id/events` | SSE |
| `GET /api/chat/threads/:id/sent/:turn` | `Sent`: exactly what the model was sent |
| `GET /api/chat/events` | SSE, the thread list |
| `POST /api/chat/attachments` | raw bytes, `X-Filename` |
| `GET /api/chat/attachments/:id` | the file |

409 with code `timed` while a timed section is running: the tutor is off.
