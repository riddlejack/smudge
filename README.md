# <img src="web/public/mark.svg" alt="" width="34"> Smudge

**Find what's costing you points. Prove you fixed it.**

You miss a question, read the explanation, redo it and get it right. Mostly that shows you remember the answer. Then the same idea gets you again on test day.

Smudge doesn't count a miss as fixed until you get a *new* question like it right on a later day.

![A made-up student's misses. Four boxes in a row: 0 just missed, 2 ready to redo, 26 to try a new one of, 38 fixed. Under them, an answer sheet with each wrong pick crossed out in red and the right answer ringed.](docs/img/fixed.webp)

Free practice for the GRE, LSAT, GMAT, SAT and ACT, and a starting set for the MCAT. It runs on your own computer. No account.

## Get it

On a Mac or Linux, open Terminal and paste this:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh && ~/.local/bin/uv tool install https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz && ~/.local/bin/smudge
```

It installs [uv](https://docs.astral.sh/uv/), which fetches Python and the app, then opens the app in your browser. That takes a minute or two and needs no account.

Tomorrow, open Terminal and type `smudge`. Leave that window open while you study, because closing it stops the app. To look around first as a made-up student, type `smudge demo`.

<details>
<summary>Windows</summary>

Open PowerShell and paste this:

```powershell
irm https://astral.sh/uv/install.ps1 | iex; & "$HOME\.local\bin\uv.exe" tool install https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz; & "$HOME\.local\bin\smudge.exe"
```

</details>

## What it's like to use

**Start with a 15 minute set.** It makes a first guess at your level in each section, and your answers correct it from there.

**Then it tells you what to do next.** Each topic gets a cost in misses a test, and the costliest comes first. With too few answers to know, it says how many more it needs.

![The Today page of a made-up GRE student. The number 10, their likely misses a test, is filled in on a bubble sheet. Beside it: 5 new questions on data analysis, which costs them the most.](docs/img/cost.webp)

**Miss one and find out why.** You see the key step and the trap you fell for. A tutor can draw it for you. It holds the answer back until you have tried.

![A missed circle question with its key step and trap. Beside it the tutor has drawn the sector and says the picked answer added the radius to the arc.](docs/img/tutor.webp)

**Keep missing a math topic and it looks underneath.** Miss three of your last five on percents, and it offers ratios, because percents build on them. (GRE, GMAT and SAT.)

**On reasoning questions, you answer before you see the choices.** You say what the right answer should do, then look. You can turn that off.

A whole topic counts as closed only after new questions right on three different days, some of them on the clock. Ten more on a topic never repeats one you have seen, and when a topic runs out it says so. It downloads or links to the free official tests, and timed sections use the real lengths.

The pictures show made-up students.

## Why not just ask ChatGPT or Claude?

You can, and the tutor here is one of them. A plain chat doesn't know what you missed last week, and it can get the answer wrong. Here every question has a stored key that was checked before you saw it: worked out two ways in code, matched by three AI solvers that could not see it, or printed by the publisher.

## Which exams

| | Exams | What you get |
|---|---|---|
| Full practice | LSAT, GRE, GMAT, SAT, ACT | About 450 to 640 different questions each |
| Starting set | MCAT (427) | Checked questions, but not enough to rely on alone, and thin on sociology. The exam's page says what is missing |
| Your own | Anything with an outline | Your AI writes the questions and a second check throws out the ones it can't match. We have not checked them |

## The tutor

It runs the Claude Code, Codex or Antigravity you are signed in to, or an Anthropic, OpenAI or Gemini API key. Practice works without one.

You can also practice from inside Claude Code, Codex, or the Claude and ChatGPT desktop apps. Sources in the app has the steps. Then type "quiz me": questions come up in the chat, and your answers land in the same record. In Claude Code you can install it as a plugin instead of the app:

```
/plugin install smudge --marketplace riddlejack/smudge
```

Then type "set up Smudge". Claude asks which test you are taking, gives you a first question in the chat, and opens the app in your browser when you want it. It needs uv, the small tool from [Get it](#get-it). If you do not have it, Claude installs it, and then you open a new terminal window and start Claude Code again.

## If you pay for a prep site

Keep it. Paste your results, bring a file, or type your totals, and they count here too. The steps for each site come from its public pages; none has been tried with a real account yet. See [how imports work](docs/IMPORT.md), or write [a small connector](connectors/README.md) for the site.

## What it can't do yet

- The question bank is still small: about 430 to 640 different questions an exam. After that you need the official ones.
- AI models wrote the questions. Code or other AI models checked the keys, and no teacher has reviewed them. If one looks wrong, "Something wrong?" in the app is the way to say so.
- Outside the LSAT, many of our reading and reasoning questions are easier to guess from the choices than real ones. Use official tests to judge your level.
- Difficulty is our estimate, and the math is mostly medium. For a top score, use the official tests as well.
- Some question formats are missing: the exam's "About" part in Settings says which.
- It never predicts a score from our own questions. Only official tests give one, where the publisher prints a table.
- The SAT and ACT sections do not adapt, and the GRE essay is only a link to ETS's free page.
- It does not work on claude.ai in a browser, or on a phone away from this computer.

## Your records

They stay in `~/.smudge` on your computer. What you give the tutor goes to the AI you picked: your questions, and any screenshots, outlines or notes you add. Nothing else in your record leaves, and "What the model was sent" shows every word of it. Settings can export everything.

## Working on it

Python 3.11 or newer, the standard library and one PDF reader. The page is React and comes already built. Start with [AGENTS.md](AGENTS.md).

```sh
python -m pip install -e . && python -m unittest discover -s tests
cd web && npm ci && npm run dev
```

New questions are welcome. [docs/ITEMS.md](docs/ITEMS.md) has the format and [tools/gate](tools/gate/README.md) has the check each one must pass. Never copy or reword a real test question.

The code is MIT and the questions are CC BY 4.0; [notices](THIRD_PARTY_NOTICES.md) lists the work of others. Not connected with LSAC, ETS, GMAC, College Board or ACT, whose names are their trademarks.
