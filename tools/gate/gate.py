"""The gate for questions whose answer is a matter of reading, not arithmetic. A question ships only when it passes here.

    python tools/gate/gate.py draft.json --official ~/official-tests

draft.json is a pack (docs/ITEMS.md); key_origin may be missing. Writes draft.gate/{accepted.json, rejects.json, report.txt}. See README.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "src")]

from plants import GIVEAWAY, PLANTS, style_of  # noqa: E402
from similar import CLOSE, Official  # noqa: E402
from solvers import COMPANY, SolverError, ask  # noqa: E402

from smudge.bank import check_pack  # noqa: E402
from smudge.exams import load_exam  # noqa: E402
from smudge.items import check_item, check_passage, grade  # noqa: E402

SOLVERS = "claude:sonnet:medium,codex:gpt-6.2-sol:medium,agy:gemini-4-neon:medium"
SPARES = "codex:gpt-6.1-terra:medium,claude:haiku"
GIVEN_AWAY = 80  # rejected when all three guess right from the choices alone and each is this sure. "Two of three right" is no use: 33 of 40 real questions fail it
KNOWN = 60  # rejected when any solver is this sure it retells a real question
LETTERS = "ABCDEFGHIJKL"

SOLVE = ("You check questions for a test prep book. Solve each one from the text given, the way a careful test taker would. You have no tools. "
         "Some questions are broken: two choices may be equally right, or none may be.")
SOLVE_ASK = """Answer every question below. For each one give
- n: its number
- answer: your answer as a list, in the form the question asks for
- none: true when no choice is right (still put the closest one in answer), else false
- second: every other choice that is also defensible, in the same form. Defensible means a careful expert with only this text could not rule it out: it is as good an answer as yours. A choice that is merely tempting is not defensible. Empty when your answer is the only one
- why: when none is true or second is not empty, one sentence saying what is wrong with the question. Name a choice by its words, never by its letter. Else empty"""
SOLVE_SCHEMA = {"answer": {"type": "array", "items": {"type": "string"}}, "none": {"type": "boolean"}, "second": {"type": "array", "items": {"type": "string"}},
                "why": {"type": "string"}}

GUESS = "You test whether multiple-choice questions give themselves away. The text each question is about has been removed. You have no tools."
GUESS_ASK = """For each question below, pick the choice most likely to be right from its own choices alone. Do not use the wording of the other questions. For each one give
- n: its number
- answer: your pick as a list, in the form the question asks for
- sure: 0 to 100, how sure you are. With nothing to go on, say the chance figure printed with the question. Go above 50 only when the choices themselves point to the answer
- why: what in the choices points to it, in one sentence. Name a choice by its words, never by its letter. Empty when it is a blind guess"""
GUESS_SCHEMA = {"answer": {"type": "array", "items": {"type": "string"}}, "sure": {"type": "integer"}, "why": {"type": "string"}}

RECALL = "You know the published questions of the big exams well: LSAT, GMAT, GRE, SAT, ACT, MCAT, CFA, CPA, FINRA and the main paid courses for each. You have no tools."
RECALL_ASK = """Any of these questions may retell a real published test question with new names or a new topic. Most, or all, may be original. For each one give
- n: its number
- known: true only when you can recall the one real question it follows step by step
- sure: 0 to 100
- why: one line on what the real question is about, or empty"""
RECALL_SCHEMA = {"known": {"type": "boolean"}, "sure": {"type": "integer"}, "why": {"type": "string"}}
SHEETS = {"solve": (SOLVE, SOLVE_ASK, SOLVE_SCHEMA), "guess": (GUESS, GUESS_ASK, GUESS_SCHEMA), "recall": (RECALL, RECALL_ASK, RECALL_SCHEMA)}


def schema(fields: dict[str, Any]) -> dict[str, Any]:
    row = {"type": "object", "properties": {"n": {"type": "integer"}, **fields}, "required": ["n", *fields], "additionalProperties": False}
    return {"type": "object", "properties": {"answers": {"type": "array", "items": row}}, "required": ["answers"], "additionalProperties": False}


# ---- one sheet: what a solver reads, and how its letters map back ----
def _figure(fig: Any) -> str:
    if not fig:
        return ""
    if fig.get("kind") == "table":
        rows = [fig.get("columns") or [], *(fig.get("rows") or [])]
        return "\n[Table]\n" + "\n".join(" | ".join(str(c.get("text", c) if isinstance(c, dict) else c) for c in r) for r in rows)
    return "\n[Figure, as the data it is drawn from]\n" + json.dumps(fig, ensure_ascii=False)


def _marks(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\{#(\w+)\}", r"[\1](mark \2)", text)


def passage_text(p: dict[str, Any]) -> str:
    parts = [f"{x['label']}\n{x.get('body') or ''}{_figure(x.get('figure'))}" for x in p.get("parts") or []]
    return _marks("\n\n".join(x for x in [p.get("title") or "", p.get("body") or "", *parts] if x) + _figure(p.get("figure")))


def _shuffled(choices: list[dict[str, str]], rng: random.Random) -> tuple[dict[str, str], str]:
    order = rng.sample(choices, len(choices))
    return {LETTERS[i]: str(c["id"]) for i, c in enumerate(order)}, "\n".join(f"{LETTERS[i]}. {c['text']}" for i, c in enumerate(order))


def show(item: dict[str, Any], rng: random.Random, hide: bool) -> tuple[dict[str, dict[str, str]], str]:
    """(letters per slot, text). With hide, only the question line and the choices: no passage, argument, sentence or figure.
    An item marked `_knowledge` loses the question line too: someone who knows the subject may answer from it, and that is the point."""
    r, stem = item["response"], _marks(re.sub(r"\{\{(\w+)\}\}", r"____(\1)", str(item["stem"])))
    if hide:
        paras = [x for x in stem.split("\n\n") if x.strip()]
        stem = paras[-1] if len(paras) > 1 or item.get("passage") or item.get("body") or item.get("figure") else ""
        stem = "(sentence removed)" if "____" in stem else stem or "(question removed)"
        stem = "(question removed)" if item.get("_knowledge") else stem
    lines = [str(item.get("directions") or "") if not hide else "", stem, _figure(item.get("figure")) if not hide else ""]
    if item.get("focus") and not hide:
        lines.append(f"(The question points at mark {item['focus']}.)")
    kind, maps, form = r["kind"], {}, ""
    if kind in ("one", "many", "grid"):
        maps[""], text = _shuffled(item["choices"], rng)
        if kind == "grid":
            lines += ["Rows:", *(f"{s['id']}: {s['label']}" for s in r["slots"]), "Choices for every row:"]
            maps = {s["id"]: maps[""] for s in r["slots"]}
        lines.append(text)
    if kind == "form":
        lines.append("Fill in every row:")
        for s in r["slots"]:
            if s.get("choices"):
                maps[s["id"]], text = _shuffled(s["choices"], rng)
                lines += [f"Row {s['id']}: {s['label']}. Pick one:", text]
            else:
                maps[s["id"]] = {}
                lines.append(f"Row {s['id']}: {s.get('before') or ''} {s['label']} {s.get('after') or ''}. Type a number.")
    for s in r.get("slots") or [] if kind == "blanks" else []:
        maps[s["id"]], text = _shuffled(s["choices"], rng)
        lines += [f"Blank {s['id']}:", text]
    n = len(next((m for m in maps.values() if m), {})) or 1
    if kind == "one":
        form, chance = "one letter", 100 / n
    elif kind == "many":
        form, chance = (f"exactly {r['pick']} letters" if r.get("pick") else "every letter that is right, one or more"), 100 / n
    elif kind == "number":
        form, chance = "a number", 0
    elif kind == "form":
        form, chance = f"one entry for each of {', '.join(maps)}, written like \"{next(iter(maps))}=A\" for a pick or \"{next(iter(maps))}=1234.5\" for a number", 0
    else:
        form, chance = f"one entry for each of {', '.join(maps)}, written like \"{next(iter(maps))}=A\"", 100 / n ** len(maps)
    lines.append(f"Answer: {form}." + (f" Chance: {chance:.0f}." if hide else ""))
    return maps, "\n".join(x for x in lines if x)


def read_answer(raw: Any, item: dict[str, Any], maps: dict[str, dict[str, str]]) -> Any:
    """The solver's letters as real choice ids, in the shape items.grade wants. None when it cannot be read."""
    kind, raw = item["response"]["kind"], [str(x).strip() for x in raw or []]
    if kind == "number":
        return raw[0] if raw else None
    if kind in ("one", "many"):
        got = [maps[""].get(m.group(1).upper()) for x in raw for m in [re.match(r"\(?([A-La-l])(?![A-Za-z])", x)] if m]
        if not got or None in got:
            return None
        return got[0] if kind == "one" and len(got) == 1 else got if kind == "many" else None
    out = {}
    if kind == "form":
        for x in raw:
            slot, _, v = re.sub(r"^row\s+", "", x, flags=re.I).partition("=")
            slot, v = slot.strip(), v.strip()
            if slot in maps:
                m = re.match(r"\(?([A-La-l])(?![A-Za-z])", v)
                out[slot] = (maps[slot].get(m.group(1).upper()) if m else None) if maps[slot] else v
        return out if set(out) == set(maps) and None not in out.values() else None
    for x in raw:
        m = re.match(r"(?:blank\s+|row\s+)?(.+?)\s*[=:]\s*\(?([A-La-l])(?![A-Za-z])", x, re.I)
        if m and m.group(1) in maps:
            out[m.group(1)] = maps[m.group(1)].get(m.group(2).upper())
    return out if set(out) == set(maps) and None not in out.values() else None


def read_seconds(raw: Any, item: dict[str, Any], maps: dict[str, dict[str, str]], answer: Any) -> list[str]:
    """Other choices the solver would defend, as ids ("ii=C" for a blank). Repeats of its own answer do not count."""
    out = []
    for x in [str(x).strip() for x in raw or []]:
        if item["response"]["kind"] in ("one", "many"):
            real = [maps[""].get(ch) for ch in re.findall(r"(?<![A-Za-z])[A-L](?![A-Za-z])", x[:12])]
            out += [c for c in real if c and c not in (answer if isinstance(answer, list) else [answer])]
        else:
            m = re.match(r"(?:blank\s+|row\s+)?(.+?)\s*[=:]\s*\(?([A-La-l])(?![A-Za-z])", x, re.I)
            real = maps.get(m.group(1), {}).get(m.group(2).upper()) if m else None
            if real and real != (answer or {}).get(m.group(1)):
                out.append(f"{m.group(1)}={real}")
    return sorted(set(out))


def sheet(what: str, items: list[dict[str, Any]], passages: dict[str, dict[str, Any]], seed: str) -> tuple[str, dict[int, tuple[dict, dict]]]:
    """(prompt, {number: (item, letters)}). Order and letters differ per seed. Questions on one passage stay together, unless it is hidden."""
    rng, groups, hide = random.Random(seed), defaultdict(list), what == "guess"
    for i in items:
        groups[i["id"] if hide or not i.get("passage") else f"p:{i['passage']}"].append(i)
    out, rows, n = [], {}, 0
    for g in rng.sample(sorted(groups), len(groups)):
        first = groups[g][0]
        body = passage_text(passages[first["passage"]]) if first.get("passage") else first.get("body")
        if body and not hide:
            out.append(f"=== Passage for question{'s' if len(groups[g]) > 1 else ''} {', '.join(str(n + k + 1) for k in range(len(groups[g])))} ===\n{body}")
        for i in groups[g]:
            n += 1
            maps, text = show(i, rng, hide)
            rows[n] = (i, maps)
            out.append(f"--- Question {n} ---\n{text}")
    return "\n\n".join([SHEETS[what][1], *out]), rows


# ---- one solver, one sheet ----
def votes_from(what: str, reply: Any, rows: dict[int, tuple[dict, dict]]) -> dict[str, dict[str, Any]]:
    """{item id: vote}. A question the solver skipped has no vote."""
    by_n = {a.get("n"): a for a in (reply or {}).get("answers") or [] if isinstance(a, dict)}
    out = {}
    for n, (item, maps) in rows.items():
        a = by_n.get(n) or {}
        ans = read_answer(a.get("answer"), item, maps)
        if n not in by_n or (what != "recall" and ans is None):
            continue
        out[item["id"]] = {"answer": ans, "right": bool(grade(item, ans)[0]), "why": str(a.get("why") or ""), "sure": int(a.get("sure") or 0),
                           "known": bool(a.get("known")), "none": bool(a.get("none")), "second": read_seconds(a.get("second"), item, maps, ans)}
    return out


def noticed(plant: dict[str, Any], v: dict[str, Any] | None) -> bool:
    """Did the solver see what is wrong with this planted question?"""
    if not v:
        return False
    if plant["defect"] == "giveaway":
        return v["right"]
    if plant["defect"] == "none":
        return v["none"]
    if plant["defect"] == "two":
        return not v["none"] and {v["answer"], *v["second"]} >= {plant["key"], plant["also"]}
    return v["answer"] == plant["truth"] and not v["none"]


def run(what: str, solver: str, spares: list[str], items: list[dict], plants: list[dict], passages: dict, seed: str, raw: Path, log: list[str]) -> dict[str, Any] | None:
    """Votes from this solver, or from a spare when it breaks or misses a planted question twice. None when nobody is left."""
    system, _, fields = SHEETS[what]
    for attempt in range(2 + len(spares)):
        if attempt < 2:
            who = solver
        elif spares:
            who = spares.pop(0)  # shared by the three, so two of them never end up on the same spare
        else:
            break
        prompt, rows = sheet(what, items + plants, passages, f"{seed}:{who}:{what}:{attempt}")
        saved = raw / f"{hashlib.sha256((who + prompt).encode()).hexdigest()[:12]}-{what}-{who.split(':')[0]}.json"
        try:
            if saved.exists():  # the same sheet to the same solver: no need to pay twice
                got = json.loads(saved.read_text(encoding="utf-8"))
            else:
                got = ask(who, system, prompt, schema(fields))
                saved.write_text(json.dumps({"solver": who, **got, "prompt": prompt}, ensure_ascii=False, indent=1))
        except SolverError as exc:
            log.append(f"{who} {what}: {exc}")
            continue
        votes = votes_from(what, got["reply"], rows)
        skipped = [i["id"] for i in items if i["id"] not in votes]
        missed = [p["id"] for p in plants if not noticed(p, votes.get(p["id"]))]
        if missed or len(skipped) > len(items) / 5:
            log.append(f"{who} {what}: " + (f"missed the planted {', '.join(missed)}" if missed else f"no usable answer for {len(skipped)} of {len(items)}"))
            saved.replace(saved.with_suffix(".missed.json"))  # kept to read, never reused
            continue
        return {"solver": who, "name": got["name"], "votes": votes, "tokens": got["tokens"], "seconds": got["seconds"]}
    return None


# ---- the rule ----
def _say(v: Any) -> str:
    return ", ".join(f"{k}={x}" for k, x in v.items()) if isinstance(v, dict) else ", ".join(v) if isinstance(v, list) else str(v)


def judge(item: dict[str, Any], got: dict[str, list[dict]]) -> list[str]:
    """Every reason to turn a question away. Empty means every solver matched the key and saw no second answer, the choices do not give it away,
    and nobody knows it from a real test."""
    out = []
    for s in got["solve"]:
        v = s["votes"].get(item["id"])
        why = f" {v['why']}" if v and v["why"] else ""
        if not v:
            out.append(f"{s['name']}: gave no usable answer.")
        elif v["none"]:
            out.append(f"{s['name']}: no choice is right.{why}")
        elif not v["right"]:
            out.append(f"{s['name']}: answered {_say(v['answer'])}, the key is {_say(item['key'])}.{why}")
        elif v["second"]:
            out.append(f"{s['name']}: {_say(v['second'])} is also defensible.{why}")
    guesses = [(g["name"], g["votes"].get(item["id"])) for g in got["guess"]]
    if all(v and v["right"] and v["sure"] >= GIVEN_AWAY for _, v in guesses):
        out.append("The choices give it away. " + " ".join(f"{name}: {v['why']}" for name, v in guesses))
    for r in got["recall"]:
        v = r["votes"].get(item["id"])
        if v and v["known"] and v["sure"] >= KNOWN:
            out.append(f"{r['name']} knows it from a real test ({v['sure']}% sure): {v['why']}")
    return out


def batches(items: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    """At most `size` a batch. Questions on one passage are never split."""
    groups = defaultdict(list)
    for i in items:
        groups[i.get("passage") or i["id"]].append(i)
    out: list[list[dict]] = []
    for g in groups.values():
        if out and len(out[-1]) + len(g) <= size:
            out[-1] += g
        else:
            out.append(list(g))
    return out


def pick_plants(items: list[dict[str, Any]], seed: str) -> list[dict[str, Any]]:
    """One of each defect, in the styles of the questions around them."""
    rng, styles, by = random.Random(seed), [style_of(i) for i in items], {(p["style"], p["defect"]): p for p in PLANTS}
    return [by[rng.choice(styles), d] for d in ("two", "none", "wrong")]


def own_words(item: dict[str, Any], passages: dict[str, dict[str, Any]]) -> list[str]:
    """What the writer wrote, without the question line, which every test words alike."""
    paras = [x for x in str(item["stem"]).split("\n\n") if x.strip()]
    texts = [c["text"] for c in item.get("choices") or []] + [c["text"] for s in item["response"].get("slots") or [] for c in s.get("choices") or []]
    if item.get("passage"):
        return [passage_text(passages[item["passage"]]), "" if item["response"].get("in_passage") else " ".join(texts)]
    return [" ".join([*(paras[:-1] or paras), *texts])]


def chance_of(item: dict[str, Any]) -> float:
    r, n = item["response"], len(item.get("choices") or [])
    if r["kind"] == "one":
        return 1 / n
    if r["kind"] == "blanks":
        return 1 / math.prod(len(s["choices"]) for s in r["slots"])
    if r["kind"] == "grid":
        return 1 / n ** len(r["slots"])
    if r["kind"] == "form":
        return 0
    if r["kind"] == "many":
        return 1 / math.comb(n, r["pick"]) if r.get("pick") else 1 / (2 ** n - 1)
    return 0


def check_batch(items: list[dict], passages: dict, solvers: list[str], spares: list[str], seed: str, raw: Path, log: list[str], knowledge: bool = False) -> dict[str, list[dict]] | str:
    """{solve, guess, recall}: one entry per solver. Or the reason this batch has to be run again."""
    sets = {"solve": (items, pick_plants(items, seed)), "recall": (items, []),
            "guess": ([i | ({"_knowledge": True} if knowledge else {}) for i in items if not i["response"].get("in_passage")], [GIVEAWAY])}  # sentences from the passage would show the passage
    with ThreadPoolExecutor(9) as pool:
        left = {what: list(spares) for what in sets}
        jobs = {what: [pool.submit(run, what, s, left[what], some, plants, passages, seed, raw, log) for s in solvers] for what, (some, plants) in sets.items()}
        got = {what: [j.result() for j in js] for what, js in jobs.items()}
    if any(None in x for x in got.values()):
        return "fewer than three solvers were awake"
    if len({s["solver"].split(":")[0] for s in got["solve"]}) < 2:
        return "every solver came from one company"
    return got


def gate(path: Path, out: Path, official: Official | None, solvers: list[str], spares: list[str], size: int) -> int:
    """0 when every question got a verdict, 2 when a batch has to be run again."""
    data = json.loads(path.read_text(encoding="utf-8"))
    exam, today = load_exam(data["exam"]), date.today()
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    passages = {p["id"]: p for p in data.get("passages") or []}
    items = data.get("items") or []
    knowledge = bool((exam.about or {}).get("knowledge"))
    reasons: dict[str, list[str]] = {}
    ready, log, notes, closest = [], [], [], (0.0, "")
    for i in items:
        name = str(i.get("id"))
        bad = check_item({**i, "key_origin": {"method": "blind_solves", "detail": "pending"}}, exam, passages)
        if i.get("passage") in passages:
            bad += [f"passage: {m}" for m in check_passage(passages[i["passage"]], exam)]
        if (i.get("response") or {}).get("kind") == "text":
            bad.append("a written answer has no key to check")
        if name in reasons or name in {x["id"] for x in ready}:
            bad.append("id used twice")
        if not bad and official:
            for text in own_words(i, passages):
                bad += official.problems(text)
                closest = max(closest, (official.nearest(text)[0], name)) if len(text.split()) >= 25 else closest
        if bad:
            reasons[name] = bad
        else:
            ready.append(i)
    passed, names, failed, lucky, chance, guessed = [], [], 0, 0, 0.0, 0
    for n, batch in enumerate(batches(ready, size), 1):
        seed = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()[:12]
        got = check_batch(batch, passages, solvers, spares, seed, raw, log, knowledge)
        if isinstance(got, str):
            failed += 1
            notes.append(f"Batch {n} has to be run again: {got}.")
            reasons |= {i["id"]: [f"Not checked: {got}."] for i in batch}
            continue
        names = [s["name"] for s in got["solve"]]
        notes.append(f"Batch {n}: " + ", ".join(f"{s['name']} {s['seconds']} s" for s in got["solve"]) + f". {sum(s['tokens'] for x in got.values() for s in x):,} tokens. "
                     "Each noticed all 3 planted defects.")
        for g in got["guess"]:
            seen = [i for i in batch if i["id"] in g["votes"]]
            lucky += sum(g["votes"][i["id"]]["right"] for i in seen)
            chance += sum(chance_of(i) for i in seen)
            guessed += len(seen)
        for i in batch:
            if why := judge(i, got):
                reasons[i["id"]] = why
            else:
                detail = f"{', '.join(names[:-1])} and {names[-1]} each solved it without the key on {today.day} {today:%B %Y}. All agreed, and none found a second answer."
                passed.append({**i, "key_origin": {"method": "blind_solves", "detail": detail}})
    head = {k: v for k, v in data.items() if k not in ("passages", "items", "why")}

    def pack(some: list[dict]) -> dict[str, Any]:
        used = {i.get("passage") for i in some}
        return {**head, "passages": [p for p in passages.values() if p["id"] in used], "items": some}
    if passed:
        errors, warnings = check_pack(pack(passed))
        notes += [f"Pack error: {m}" for m in errors] + [f"Warning: {m}" for m in warnings]
    (out / "accepted.json").write_text(json.dumps(pack(passed), ensure_ascii=False, indent=1) + "\n")
    turned = [i for i in items if str(i.get("id")) in reasons]
    (out / "rejects.json").write_text(json.dumps({**pack(turned), "why": reasons}, ensure_ascii=False, indent=1) + "\n")
    if guessed:
        notes.append(f"From the choices alone: {lucky / guessed:.0%} right, chance is {chance / guessed:.0%}.")
    notes.append(f"Compared with {len(official.files)} official files. Closest: {closest[1]} at {closest[0]:.2f}, limit {CLOSE}." if official
                 else "NOT compared with official tests. Pass --official FOLDER.")
    lines = [f"{path.name}: {len(passed)} of {len(items)} passed", *notes, *(f"Retried: {x}" for x in log), ""]
    lines += [f"ok   {i['id']}" for i in passed] + [f"no   {k}\n" + "\n".join(f"       {r}" for r in v) for k, v in reasons.items()]
    (out / "report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 2 if failed else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gate.py", description="Accept a question only when three blind solvers agree with its key.")
    p.add_argument("packs", nargs="+", type=Path, help="draft packs, in the shape of docs/ITEMS.md")
    p.add_argument("--official", action="append", type=Path, default=[], metavar="FOLDER", help="real tests on this computer to compare with (.pdf, .docx, .json, .jsonl). Repeat for more")
    p.add_argument("--out", type=Path, help="where results go (default: draft.gate beside draft.json). One pack only")
    p.add_argument("--solvers", default=SOLVERS, help=f"three, as company:model:effort (default {SOLVERS})")
    p.add_argument("--spares", default=SPARES, help=f"used when one breaks (default {SPARES})")
    p.add_argument("--batch", type=int, default=20, help="questions per sheet (default 20)")
    a = p.parse_args(argv)
    solvers, spares = a.solvers.split(","), [x for x in a.spares.split(",") if x]
    if len(solvers) < 3 or len({s.split(":")[0] for s in solvers}) < 2 or any(s.split(":")[0] not in COMPANY for s in solvers + spares):
        p.error("three solvers from at least two of claude, codex and agy")
    if a.out and len(a.packs) > 1:
        p.error("--out works with one pack")
    if missing := [str(f) for f in a.official + a.packs if not f.exists()]:
        p.error(f"not found: {', '.join(missing)}")
    official = Official(a.official) if a.official else None
    if official and not official.files:
        p.error("no .pdf, .docx, .json or .jsonl text found in --official")
    return max(gate(f, a.out or f.with_suffix(".gate"), official, solvers, spares, a.batch) for f in a.packs)


if __name__ == "__main__":
    sys.exit(main())
