# Working on Smudge

For any coding or study agent. Contracts: `docs/API.md` (HTTP), `docs/ITEMS.md` (questions), `web/src/api/types.ts` (shapes), `src/smudge/migrations/` (records). When several agents share a checkout, `docs/OWNERS.md` says who edits what.

## Rules

1. **No personal data in the repo.** Records live in `~/.smudge` or `$SMUDGE_HOME`. Never commit a database, a profile, cookies, audio, or a publisher's question text. Run `python scripts/check_leaks.py` before a commit.
2. **Tests are data.** Everything about a test is in `src/smudge/data/exams/<id>/`. An unknown test, section, type or cause is an error, never a default.
3. **Code owns every number.** Accuracy is right over answered; a blank is not a miss. Costs are misses a test with a 95% range, and "not enough yet" before that. A gap closes only on new, unaided right answers on three days, at least one on the clock. A redo never closes one.
4. **New means never shown.** `deal.py` deals sets by family (one idea, whatever its numbers). Nothing repeats unless the person taps something that says so.
5. **Every question says where its key came from.** Ship one only when `python -m smudge.bank check` passes and its key was computed, given by the publisher, or matched by three blind solvers (`tools/gate`). Never copy or reword a real question.
6. **Keys stay on the server** until the question is answered, the section and its blind review are done, or a due redo has been tried again. The tutor and the connectors use the same `tools.py`, so they follow it too.
7. **Few dependencies.** Standard library and SQLite, unless one clearly earns its place.
8. **Few words.** Plain, short, sentence case. Every error says what to do next.

Before the Python tests, install the package from the repo's top folder: `python -m pip install -e .`. Then run `python -m unittest discover -s tests`.

## The page

```sh
cd web && npm ci
npm run dev                                          # made-up data, no server. Add ?fresh for first run
API=http://127.0.0.1:8791 npm run dev -- --port 5301 # your own server
npm run check && npm test
npm run build                                        # writes src/smudge/web/, which is committed
```

`web/src/chatkit/` is a copy of a chat kit another app uses too. Change it here and say so in the pull request, so the original gets it. After that, also build the card other apps show: `cd web && npx vite build -c card/vite.config.ts`.

## Skills in `skills/`

`set-up`, `import-session`, `add-exam`, `add-site`, `diagnose`, and two by others under MIT: `socratic-tutor` (Jane Street) and `teach` (Matt Pocock).
