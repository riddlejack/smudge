"""Give every question in a pack one sub-type, by two passes that do not see each other. See README.md.

    python3 tools/label/label.py run  --out WORK PACK...            # two blind passes, agreement, a third blind vote on every split
    python3 tools/label/label.py write --out WORK PACK...           # put the settled labels into the packs, and nothing else
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "gate"), str(HERE.parents[1] / "src")]

from gate import _figure, _marks, passage_text  # noqa: E402
from solvers import SolverError, ask  # noqa: E402

from smudge.exams import load_exam  # noqa: E402

PASSES = ("claude:sonnet:medium", "codex:gpt-6.2-sol:medium")
THIRD = "agy:gemini-4-neon:medium"
SYSTEM = ("You sort test prep questions into sub-types, so a student can practise one kind at a time. You are an experienced teacher of the test. "
          "You see each question with its right answer and explanation. You have no tools. Judge only by the meanings given.")
ASK = """Every question below is of the type "{type}". Give each one exactly one of these sub-types:

{scheme}

{rule}Read the question, the right answer and the explanation. Pick the sub-type whose meaning fits best. If two fit, pick the one a student would have to master to get this question right. For each question give
- n: its number
- subtype: the id
- why: at most 12 words"""
COUNTED = {"verbal.tc_multi": lambda i: {2: "two", 3: "three"}[len(i["response"]["slots"])]}  # nothing to judge: left out of the agreement table
RIGHT = "Sort by what the RIGHT answer does, not by what the argument is about. "


def types_of(exam: str) -> dict[str, dict[str, Any]]:
    return load_exam(exam).type_by_id


def show(item: dict[str, Any]) -> str:
    r = item["response"]
    out = [str(item.get("directions") or ""), str(item.get("body") or ""), _marks(str(item["stem"])), _figure(item.get("figure"))]
    if item.get("focus"):
        out.append(f"(The question points at mark {item['focus']}.)")
    out += [f"{s['id']}: {s['label']}" for s in r.get("slots") or [] if s.get("label")]
    out += [f"{c['id']}. {c['text']}" for c in item.get("choices") or []]
    for s in r.get("slots") or []:
        out += [f"Blank {s['id']}: " + "; ".join(f"{c['id']}. {c['text']}" for c in s["choices"])] if s.get("choices") else []
    ex = item["explanation"]
    out += [f"RIGHT ANSWER: {json.dumps(item['key'], ensure_ascii=False)}", f"EXPLANATION: {ex.get('key_step', '')} {ex.get('full', '')}"]
    return "\n".join(x for x in out if x)


def sheet(kind: dict[str, Any], items: list[dict], passages: dict[str, dict], seed: str) -> tuple[str, dict[int, str]]:
    """(prompt, {number: item id}). The order of the questions and of the sub-types differs per pass."""
    rng, groups = random.Random(seed), defaultdict(list)
    for i in items:
        groups[i.get("passage") or i["id"]].append(i)
    subs = rng.sample(kind["subtypes"], len(kind["subtypes"]))
    scheme = "\n".join(f"- {s['id']}: {s['name']}. {s.get('about', '')}".rstrip() for s in subs)
    out = [ASK.format(type=kind["name"], scheme=scheme, rule=RIGHT if kind["id"].startswith("lr.") else "")]
    rows: dict[int, str] = {}
    for g in rng.sample(sorted(groups), len(groups)):
        if g in passages:
            out.append(f"=== Passage for the next {len(groups[g])} ===\n{passage_text(passages[g])}")
        for i in groups[g]:
            rows[len(rows) + 1] = i["id"]
            out.append(f"--- Question {len(rows)} ---\n{show(i)}")
    return "\n\n".join(out), rows


def label(solver: str, kind: dict[str, Any], items: list[dict], passages: dict, raw: Path) -> dict[str, dict[str, str]]:
    """{item id: {subtype, why}} from one model. The same sheet is never paid for twice."""
    ids = [s["id"] for s in kind["subtypes"]]
    row = {"n": {"type": "integer"}, "subtype": {"type": "string", "enum": ids}, "why": {"type": "string"}}
    schema = {"type": "object", "properties": {"answers": {"type": "array", "items": {"type": "object", "properties": row, "required": list(row), "additionalProperties": False}}},
              "required": ["answers"], "additionalProperties": False}
    out: dict[str, dict[str, str]] = {}
    left = items
    for _ in range(4):
        prompt, rows = sheet(kind, left, passages, f"{solver}:{kind['id']}:0")
        saved = raw / f"{hashlib.sha256((solver + prompt).encode()).hexdigest()[:16]}.json"
        try:
            got = json.loads(saved.read_text()) if saved.exists() else ask(solver, SYSTEM, prompt, schema)
        except SolverError as exc:
            print(f"{solver} {kind['id']}: {exc}", file=sys.stderr)
            continue
        before = len(out)
        for a in got["reply"].get("answers") or []:
            if a.get("n") in rows and a.get("subtype") in ids:
                out[rows[a["n"]]] = {"subtype": a["subtype"], "why": str(a.get("why") or "")}
        if len(out) > before and not saved.exists():
            saved.write_text(json.dumps(got, ensure_ascii=False))
        elif len(out) == before:
            saved.unlink(missing_ok=True)  # nothing usable: ask again
        left = [i for i in items if i["id"] not in out]
        if not left:
            return out
    raise SystemExit(f"{solver} gave no usable label for {len(left)} of {kind['id']}. Run again.")


def batches(items: list[dict], size: int) -> list[list[dict]]:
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


def everyone(solver: str, by_type: dict[tuple[str, str], list[dict]], passages: dict, raw: Path, size: int) -> dict[str, dict[str, str]]:
    jobs = [(types_of(e)[t], b) for (e, t), items in by_type.items() for b in batches(items, size)]
    with ThreadPoolExecutor(6) as pool:
        return {k: v for part in pool.map(lambda j: label(solver, j[0], j[1], passages, raw), jobs) for k, v in part.items()}


def agreement(pairs: list[tuple[str, str]]) -> tuple[float, float]:
    """(share the same, share expected by chance)."""
    n, a, b = len(pairs), Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    return sum(x == y for x, y in pairs) / n, sum(a[k] * b[k] for k in a) / n ** 2


def kappa(po: float, pe: float) -> float | None:
    return None if pe == 1 else (po - pe) / (1 - pe)


def table(by_type: dict[tuple[str, str], list[dict]], one: dict, two: dict) -> list[dict[str, Any]]:
    """One row per type, then one for all: chance is averaged over the types, so mixing types does not flatter it."""
    rows, n, same, chance = [], 0, 0.0, 0.0
    for (e, t), items in sorted(by_type.items()):
        po, pe = agreement([(one[i["id"]]["subtype"], two[i["id"]]["subtype"]) for i in items])
        k = kappa(po, pe)
        rows.append({"exam": e, "type": t, "questions": len(items), "agree": round(100 * po), "kappa": None if k is None else round(k, 2)})
        n, same, chance = n + len(items), same + po * len(items), chance + pe * len(items)
    k = kappa(same / n, chance / n)
    return [*rows, {"exam": "all", "type": "all", "questions": n, "agree": round(100 * same / n), "kappa": None if k is None else round(k, 2)}]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["run", "write"])
    p.add_argument("packs", nargs="+", type=Path)
    p.add_argument("--out", type=Path, required=True, help="work folder, outside the repo")
    p.add_argument("--type", action="append", help="only this type, such as lr.weaken. Repeat for more")
    p.add_argument("--all", action="store_true", help="also label, or write over, questions that already have a sub-type")
    p.add_argument("--settle", type=Path, help='JSON {item id: sub-type}: a person\'s ruling, which beats the votes')
    p.add_argument("--batch", type=int, default=25)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    (raw := a.out / "raw").mkdir(exist_ok=True)
    result = a.out / "labels.json"
    if a.do == "write":
        labels = json.loads(result.read_text())["labels"]
        for f in a.packs:
            data = json.loads(f.read_text(encoding="utf-8"))
            for k, i in enumerate(data.get("items") or []):
                if i["id"] in labels and (a.all or not i.get("subtype")):
                    new = {}
                    for key, v in i.items():  # right after type, as docs/ITEMS.md has it
                        if key != "subtype":
                            new[key] = v
                        if key == "type":
                            new["subtype"] = labels[i["id"]]["final"]
                    data["items"][k] = new
            f.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return
    by_type: dict[tuple[str, str], list[dict]] = defaultdict(list)
    passages: dict[str, dict] = {}
    labels: dict[str, dict[str, Any]] = {}
    for f in a.packs:
        data = json.loads(f.read_text(encoding="utf-8"))
        passages |= {x["id"]: x for x in data.get("passages") or []}
        for i in data.get("items") or []:
            if types_of(i["exam"])[i["type"]].get("subtypes") and (a.all or not i.get("subtype")) and (not a.type or i["type"] in a.type):
                if i["type"] in COUNTED:
                    labels[i["id"]] = {"type": i["type"], "votes": [], "final": COUNTED[i["type"]](i), "why": []}
                    continue
                by_type[i["exam"], i["type"]].append(i)
    if not by_type:
        raise SystemExit("Nothing to judge: every question here has a sub-type. Add --all to label them again.")
    with ThreadPoolExecutor(2) as pool:
        one, two = pool.map(lambda s: everyone(s, by_type, passages, raw, a.batch), PASSES)
    rows = table(by_type, one, two)
    split = {k: [i for i in v if one[i["id"]]["subtype"] != two[i["id"]]["subtype"]] for k, v in by_type.items()}
    third = everyone(THIRD, {k: v for k, v in split.items() if v}, passages, raw, a.batch)
    ruled = json.loads(a.settle.read_text()) if a.settle else {}
    open_ = []
    for (e, t), items in by_type.items():
        for i in items:
            votes = [x[i["id"]]["subtype"] for x in (one, two, third) if i["id"] in x]
            top, n = Counter(votes).most_common(1)[0]
            final = ruled.get(i["id"]) or (top if n >= 2 else None)
            labels[i["id"]] = {"type": t, "votes": votes, "final": final, "why": [x[i["id"]]["why"] for x in (one, two, third) if i["id"] in x]}
            if final is None:
                open_.append(i["id"])
    result.write_text(json.dumps({"agreement": rows, "labels": labels}, ensure_ascii=False, indent=1))
    print("| Exam | Type | Questions | Agree | Kappa |\n|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['exam']} | {r['type']} | {r['questions']} | {r['agree']}% | {'-' if r['kappa'] is None else r['kappa']} |")
    print(f"\nSplit and sent to a third vote: {sum(map(len, split.values()))}. Still open, needs --settle: {', '.join(open_) or 'none'}")


if __name__ == "__main__":
    main()
