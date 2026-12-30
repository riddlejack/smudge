---
name: diagnose
description: Work out why the student missed a question and save the cause from their test's own list. Use when they ask why they keep missing something.
---

# Why did I miss it?

Needs the Smudge connector (`skills/set-up`).

1. `search` with `kind: "miss"`, then `read` one. A miss with a redo due has its key hidden: have them try it again first.
2. Work the question yourself before you look at the key, and check that the key holds.
3. Ask what they were thinking. Their account wins over your guess.
4. Pick one cause from the test's list (`src/smudge/data/exams/<id>/causes.json`; the connector refuses any other). If nothing shows why, say so and save nothing.
5. `act` with `do: "cause"`, one miss at a time.
6. After five or more, `progress`, then say in two lines what they have in common and which topic to practise. Quote only numbers the tools gave you.
