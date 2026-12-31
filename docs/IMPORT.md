# Bringing results in

Records live in `~/.smudge` (or `$SMUDGE_HOME`), never in this repository.

Open Sources and pick your site. It shows that site's own steps and only the ways its terms allow: a file, a paste, a screenshot read by your own AI, or typed totals. [SITES.md](SITES.md) has every site we looked at, with links. Those steps come from public pages: **nobody has tried any of them with a real account yet**, so check what comes across. A site that is not listed works too: pick "Another site".

- **Paste.** Copy the list of results on the page and paste it. A page rarely says the day, so you add it.
- **Files.** CSV, TSV, .xlsx, JSON, a saved page, or the report LawHub prints.
- **Screenshots.** The AI you are signed in to reads the picture, and you check each row before it counts.
- **Totals.** Type right and total by topic. Next time type the new totals: only the difference is added.
- **Browser extension.** Optional, on five sites. On LSAT Demon and GregMat it reads the whole history, and says first what that could cost. See [connectors/browser](../connectors/browser/README.md).

Any CSV with one line per answer works, on Sources or from a terminal:

```sh
smudge import results.csv --dry-run     # says what it would add, saves nothing
smudge import results.csv
```

Two columns are needed. Headings can be anything; the ones it does not know are told by what is in them, and you can change the guess on the page.

| Column | Reads |
|---|---|
| Topic | A question type's id or name, or a common word for it: `quant.algebra`, `Algebra`, `Weaken`. Every word is listed with where it went, and you can change it. One that fits two sections, such as `Main Point`, waits for you to pick. Your picks are remembered |
| Right or wrong | `right`, `wrong`, `correct`, `incorrect`, or a mark (`✓`, `x`, `yes`, `1`) under a heading such as `Correct`. Anything less plain is asked about before it is saved. With no such column, your answer is compared with the right answer by value: `0.75` is `3/4`, and `-5` is not `5` |
| Date | Most formats. US or day-first order is worked out from the whole file, and asked about when nothing in it says. A row with no date is left out, unless the file has no dates at all: then they count as today |
| Time | `95`, `1:35`, `1m 35s`. Plain numbers follow the heading: under `Time (min)`, `2` is two minutes |
| Test, section, question number, your answer, the right answer, difficulty, link, note | Optional. With test, section and number, a miss can be found again |

## What it asks, and what it leaves out

A tick under "Correct" is a point; under "Got it wrong?" it is a miss. When the heading and the cells do not settle that, nothing is saved until you answer one line: "3 missed, 1 right. Is that correct?" You can turn it round. It asks in the same way about dates that read two ways, and about a list with no dates that looks like one you brought in before. In a terminal, answer with `--results as-read` or `--results reversed`, `--dates month-first` or `--dates day-first`, `--again same` or `--again new`.

Every row that does not go in is counted, with the reason: a blank, a total, two answers that cannot be compared, another exam, another tab of the spreadsheet.

Reading a file again with other columns changes the answers that are already here. It keeps their days, your notes, and any answer the new reading cannot place.

Another browser extension that you allow to change what your browser sends, or to run inside the app's own page, can read your record and add to it. No web app can stop that, so install only extensions you trust.

Bringing the same file again adds nothing, whatever its name, and a newer export adds only what is new. Undo takes a file's answers out.

Bring results, not question text. A site's questions belong to the site.

A prep site with an export or an API can have its own connector: see [connectors/README.md](../connectors/README.md).
