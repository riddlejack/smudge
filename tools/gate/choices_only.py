"""How often do the choices alone give the answer away? Changes nothing: it only measures. See README.md.

    python3 tools/gate/choices_only.py run --out WORK --name NAME PACK...                    # every question in these packs
    python3 tools/gate/choices_only.py run --out WORK --name NAME --sample 40 --numbers 30   # plus a fair sample of the bank
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "src")]

from gate import GUESS, GUESS_ASK, GUESS_SCHEMA, chance_of, schema, sheet, votes_from  # noqa: E402
from solvers import SolverError, ask  # noqa: E402

BANK = HERE.parents[1] / "src/smudge/data/bank"
SOLVERS = ("claude:sonnet:medium", "codex:gpt-6.2-sol:medium", "agy:gemini-4-neon:medium")
RUNS = 2  # per solver, each with the questions and the choices in a new order
GIVEN_AWAY = 5  # of the 6 runs. Fixed before the first result was seen. By luck, one question in 600 with five choices gets there
SEED = "choices-only-2026-12-22"
FIXED = ("di.data_sufficiency",)  # the same five choices every time
ALWAYS = "\n\nAnswer every question. When you are not sure, guess, and say so with a low figure for sure."


def texts(i: dict[str, Any]) -> list[str]:
    return [c["text"] for c in i.get("choices") or []] + [c["text"] for s in i["response"].get("slots") or [] for c in s.get("choices") or []]


def kind_of(i: dict[str, Any]) -> str | None:
    """words, numbers, or None when there is nothing to guess from: typed answers, sentences of the passage, choices that never change."""
    t = texts(i)
    if not t or i["response"].get("in_passage") or i["type"] in FIXED or any("two quantities are equal" in x.lower() or "cannot be determined from the information" in x.lower() for x in t):
        return None
    wordy = sum(bool(re.search(r"[A-Za-z]{3,}", re.sub(r"\$[^$]*\$", "", x))) for x in t)
    return "words" if wordy >= .8 * len(t) else "numbers"


def pick(pool: list[dict], n: int, rng: random.Random) -> list[dict]:
    """n at random, each question type in proportion to its share of the pool."""
    by = defaultdict(list)
    for i in sorted(pool, key=lambda x: x["id"]):
        by[i["type"]].append(i)
    want = {t: n * len(v) / len(pool) for t, v in by.items()}
    got = {t: int(w) for t, w in want.items()}
    for t in sorted(want, key=lambda t: (got[t] - want[t], t))[:n - sum(got.values())]:
        got[t] += 1
    return [i for t in sorted(by) for i in rng.sample(by[t], got[t])]


def ask_sheet(job: tuple[str, int, list[dict], str], raw: Path) -> tuple[str, int, dict[str, dict]]:
    solver, run, items, seed = job
    prompt, rows = sheet("guess", items, defaultdict(dict), f"{seed}:{solver}:{run}")
    prompt = prompt.replace(GUESS_ASK, GUESS_ASK + ALWAYS, 1)
    saved = raw / f"{hashlib.sha256((solver + prompt).encode()).hexdigest()[:16]}.json"
    for _ in range(4):
        if saved.exists():
            got = json.loads(saved.read_text(encoding="utf-8"))
        else:
            try:
                got = ask(solver, GUESS, prompt, schema(GUESS_SCHEMA))
            except SolverError as exc:
                print(f"{solver}: {exc}"[:200], file=sys.stderr)
                continue
        votes = votes_from("guess", got["reply"], rows)
        if len(votes) == len(items):
            saved.write_text(json.dumps(got, ensure_ascii=False))
            return solver, run, votes
        saved.unlink(missing_ok=True)
    raise SystemExit(f"{solver} did not answer a whole sheet in four tries. Run again: finished sheets are kept.")


def wilson(k: int, n: int) -> tuple[int, int]:
    p, z = k / n, 1.96
    mid, half = (p + z * z / 2 / n) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return round(100 * max(0, mid - half)), round(100 * min(1, mid + half))


def summary(rows: list[dict]) -> str:
    groups = defaultdict(list)
    for r in rows:
        groups[r["set"]].append(r)
    out = ["| Set | Questions | Given away | 95% range | Runs right | Chance |", "|---|---|---|---|---|---|"]
    for g, v in groups.items():
        k, n = sum(r["given_away"] for r in v), len(v)
        lo, hi = wilson(k, n)
        out.append(f"| {g} | {n} | {k} ({k / n:.0%}) | {lo}% to {hi}% | {sum(r['right'] for r in v) / sum(len(r['runs']) for r in v):.0%} | {sum(r['chance'] for r in v) / n:.0%} |")
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["run"])
    p.add_argument("packs", nargs="*", type=Path)
    p.add_argument("--out", type=Path, required=True, help="work folder, outside the repo")
    p.add_argument("--name", required=True, help="results go to WORK/NAME.json. A new name also means new orders")
    p.add_argument("--sample", type=int, default=0, help="word-choice questions per exam, from the rest of the bank")
    p.add_argument("--numbers", type=int, default=0, help="number-choice questions, from all exams together")
    p.add_argument("--batch", type=int, default=20)
    p.add_argument("--at-once", type=int, default=3)
    a = p.parse_args()
    (raw := a.out / "raw").mkdir(parents=True, exist_ok=True)
    rng, sets, items = random.Random(SEED), {}, {}
    for f in a.packs:
        for i in json.loads(f.read_text(encoding="utf-8"))["items"]:
            if kind_of(i):
                items[i["id"]], sets[i["id"]] = i, f"{i['exam']} {f.stem}"
    if a.sample or a.numbers:
        rest = [i for f in sorted(BANK.glob("*/*.json")) for i in json.loads(f.read_text(encoding="utf-8")).get("items") or [] if i["id"] not in items]
        chosen = [(f"{e} bank", i) for e in sorted({i["exam"] for i in rest}) for i in pick([i for i in rest if i["exam"] == e and kind_of(i) == "words"], a.sample, rng)]
        chosen += [("number choices", i) for i in pick([i for i in rest if kind_of(i) == "numbers"], a.numbers, rng)]
        for g, i in chosen:
            items[i["id"]], sets[i["id"]] = i, g
    ids = rng.sample(sorted(items), len(items))  # new and old, all exams, mixed on the same sheets
    n = max(1, math.ceil(len(ids) / a.batch))
    jobs = [(s, r, [items[x] for x in ids[k::n]], f"{SEED}:{a.name}") for r in range(RUNS) for k in range(n) for s in SOLVERS]
    runs = defaultdict(list)
    with ThreadPoolExecutor(a.at_once) as pool:
        for solver, r, votes in pool.map(lambda j: ask_sheet(j, raw), jobs):
            for x, v in votes.items():
                runs[x].append({"solver": solver, "run": r + 1, "answer": v["answer"], "right": v["right"], "sure": v["sure"], "why": v["why"]})
    rows = []
    for x in sorted(items, key=lambda x: (sets[x], x)):
        i, right = items[x], sum(v["right"] for v in runs[x])
        rows.append({"id": x, "set": sets[x], "type": i["type"], "subtype": i.get("subtype"), "chance": round(chance_of(i), 3), "key": i["key"], "right": right,
                     "given_away": right >= GIVEN_AWAY, "runs": runs[x]})
    (a.out / f"{a.name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")
    print(summary(rows))
    print("\nBy number of runs right:", *(f"{g}: {[Counter(r['right'] for r in rows if r['set'] == g)[k] for k in range(7)]}" for g in dict.fromkeys(sets[x] for x in sorted(items, key=lambda x: sets[x]))), sep="\n  ")


if __name__ == "__main__":
    main()
