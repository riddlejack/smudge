---
name: add-site
description: Write a connector that brings results from a prep site the student pays for into Smudge. Results only, never question text. Use when asked to sync, connect or stack a prep site.
---

# Add a prep site

A connector is a folder with `site.json` and one program. Copy `connectors/sites/example` from the repo to `~/.smudge/sites/<id>/`.

1. **Look for a download first.** If the site exports results, use `import-session`. No connector needed.
2. **Read its terms.** If they forbid automated access, say so and stop at the download or typing results in.
3. **Map topics.** In `site.json`, `topics` is their name to our type id, from `src/smudge/data/exams/<exam>/types.json`. Ask about a topic you cannot place. Do not guess.
4. **Write the program.** It reads `{"since", "exam"}` from stdin and prints one result per line: `id, topic, correct, at`, and when known `given, key, seconds, difficulty, timed, url, set`. Any other field, or text long enough to be a question, is refused.
5. **Only read.** Never answer, reset, mark or open anything in a way the site would count as practice. If a page counts as an attempt when opened, do not open it.
6. **Sign-in is the student's.** Use a session they started themselves. Keep it in that folder, never in the repo, and never print it.
7. **Check, then add:**
   ```sh
   smudge connect site check ~/.smudge/sites/<id>
   smudge connect site pull ~/.smudge/sites/<id>
   ```
   Show them the count and three results against what the site says before you pull. Pull twice: the second adds nothing.

Without a checkout, put `uvx --from https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz` before `smudge`.
