# Who owns which file

Several people work in one checkout. Edit only your files. Need a change elsewhere? Ask its owner; if it blocks you, make the smallest change and say so in the commit.

`git add` your own paths, never `git add -A`. Never stash, reset, switch branch or push. If the index is locked, wait and try again.

| Lane | Files |
|---|---|
| **core** | `src/smudge/{store,db,items,contract,exams,mastery,jobs,demo,cli,server,brand}.py`, `brand.json`, `{deal,sets,record,study,plan,make,importer,fsrs,tools}.py`, `api/{__init__,__main__,http,state,today,practice,sets,review,progress,words,notes,imports}.py`, `data/exams/*/{exam,types,causes}.json`, `migrations/003`–`009`, `.github/`, `scripts/`, `pyproject.toml` |
| **chat** | `src/smudge/chat/`, `api/chat.py`, `web/src/chat/`, `web/src/ui/Rich.tsx`, `web/src/chatkit/` (a copy of a shared kit), `migrations/010`–`019` |
| **official** | `src/smudge/official/`, `api/sources.py`, `migrations/020`–`029` |
| **quant** | `src/smudge/quant/`, `data/bank/*/quant-*.json`, `data/exams/*/subtypes.{quant,di,math}.json`, `src/smudge/bank.py` |
| **verbal** | `src/smudge/verbal/`, `data/bank/*/verbal-*.json`, `data/bank/*/words-*.json`, `data/exams/*/subtypes.{lr,rc,verbal,rw,english,reading,science}.json` |
| **web-home** | `web/src/shell/`, `web/src/App.tsx`, `web/src/pages/home/`, `web/src/ui/` (not `Rich.tsx`), `web/src/styles/`, `web/src/api/mock/home.ts`, `web/{index.html,vite.config.ts,tsconfig.json,package.json}` |
| **web-practice** | `web/src/pages/practice/`, `web/src/api/mock/practice.ts` |
| **practice** (round 3) | `src/smudge/{ways,ways_run}.py`, `api/ways.py`, `data/exams/*/study.json`, `data/exams/lsat/subtypes.*.json`, `migrations/040`–`049`, `tools/label/`, `docs/STUDY.md` |
| **connect** | `src/smudge/mcp.py`, `src/smudge/connect/`, `api/connect.py`, `skills/`, `connectors/`, `web/card/`, `.claude-plugin/`, `migrations/030`–`039` |
| **exams** | `src/smudge/own.py`, `api/exams.py`, `data/exams/` and `data/bank/` of the exams added after the first five, `web/src/pages/home/{ExamPicker,ExamFacts,AddExam,AddExamPage}.tsx`, `web/src/ui/FormAnswer.tsx`, `docs/EXAMS.md` |
| **lead** | `README.md`, `AGENTS.md`, `docs/`, `web/src/api/{types,client}.ts`, `src/smudge/web/` (the built page) |

Tests: `tests/test_<lane>_*.py`, and `*.test.ts(x)` beside the web file. The tests that exist today belong to the lane whose module they test.

## Seams between lanes

- **Making questions.** Core's `POST /api/practice/make` and `/questions/:id/like` call `smudge.quant.make(exam, scope, n, avoid, like=None) -> list[item]` or `smudge.verbal.make(exam, scope, n, avoid, like=None, job=None) -> list[item]`, by section. `avoid` is a set of families already met. Each returns finished items (docs/ITEMS.md) with origin `generated`; core checks them with `items.check_item` and saves them.
- **Official tests.** `official` saves with `Store.put_passage`, `Store.put_item(..., test_id=)` and a row in `tests`. Core deals them and keeps `reserve` tests out of drills.
- **Tutor and MCP** use the same functions. Core puts them in `src/smudge/tools.py`: `screen`, `search`, `read`, `progress`, `act`, each taking `(store, **args)` and returning JSON. `chat` and `connect` wrap them and never write their own SQL for study records.
- **Timed work.** `sets.tutor_off(store)` is true while a clock runs; the chat then answers 409 `timed`. `sets.mark_aided(store, question_id)` when the tutor helps before an answer.
- **What is on screen.** A page calls `useScreen({line, label, question_id?, set_id?, pos?, chat?})`. The dock sends `line`. `useAsk()(text?)` opens the dock from a button.
- **Question figures and text** are drawn by `Rich` and `FigureView` in `web/src/ui/Rich.tsx`.
- **Name.** Always `brand.NAME` in Python and `brand.name` in the page.

## Working on the page

See AGENTS.md. Use your own ports and your own `SMUDGE_HOME`. Plain `npm run build` writes `src/smudge/web/`: only the lead runs it.
