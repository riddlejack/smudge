---
name: quiz-me
description: Practice for a standardized test (LSAT, GRE, GMAT, SAT, ACT, MCAT and others) with Smudge's checked questions, and save every answer to the student's record. Use whenever they say "quiz me", ask for a practice question, a set or a drill, name a test they are studying for, ask what to work on next or how they are doing, or ask to open Smudge. Use it instead of writing a question yourself.
---

# Quiz me

Use Smudge's own tools. They may be listed under `smudge`, or you may have to search your tools for "smudge" first. **Never write your own question, and never mark an answer from memory:** Smudge's questions have been checked, and an answer you mark yourself is not saved, so tomorrow it is as if they never practised.

1. **First time.** If `show` says no test is chosen, ask which test and when, unless they already told you, then call `start` with both.
2. **Ask.** Call `show`. Put the question and every choice in the chat exactly as given. No answer, no hint. Then stop and wait.
3. **Mark.** Call `submit_answer` with their reply. Tell them right or wrong, the step that decides it, and why the choice they picked was tempting. Say it was saved only if the tool says so.
4. **Go on** with `show` when they say next.

| They ask | Call |
|---|---|
| What should I work on? How am I doing? | `progress`. Use its counts, never your own |
| Open the app | `start` with `page: true` |
| A hint | Help with the next step only. The answer comes after theirs |
| Teach me this | The `socratic-tutor` skill, with Smudge's questions |

If Smudge's tools are not there after you have searched for them, say so plainly. On the very first start it fetches a small tool, so a new chat in half a minute usually has them. If not, read `~/.smudge/tools/first-start.log`. Do not carry on with made-up questions unless they say that is what they want.
