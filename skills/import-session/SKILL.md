---
name: import-session
description: Turn a practice log, CSV, score report, PDF or screenshots from any prep site or book into checked Smudge answers. Also Claude and ChatGPT chat exports.
---

# Bring results in

The page does this for most files: Sources, Bring a spreadsheet. Use this skill for a PDF, a screenshot or a file it cannot read.

1. Write a CSV with one line per answer: `question_id,topic,date,result,given,seconds,difficulty`. Only `topic` and `result` are needed. `docs/IMPORT.md` has the forms it reads.
2. Use the topic names of the student's test. `smudge check-exam <id>` confirms the test; the ids are in `src/smudge/data/exams/<id>/types.json`. Do not guess a topic you cannot see: leave it as written and it is listed as unclear.
3. Run it dry, tell the student the counts, then save:
   ```bash
   smudge import /path/to/results.csv --dry-run
   smudge import /path/to/results.csv
   ```
   The same file twice adds nothing.
4. Leave question text out. Never store or commit a prep site's password or cookies.
5. For past chats, the student downloads their export (Claude: Settings, Privacy, Export data. ChatGPT: Settings, Data controls, Export). Then Sources, Bring in, and they tick which to keep.
   Never tick chats for them: an export holds everything they have ever asked. From a terminal, `smudge connect chats FILE.zip` lists them and saves nothing.
