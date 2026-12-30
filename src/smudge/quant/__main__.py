"""python -m smudge.quant pack            write the starter packs in data/bank
python -m smudge.quant show gre-both-roots 3   print three questions to read
python -m smudge.quant list gre               templates by topic"""
from __future__ import annotations

import json
import sys
from collections import Counter

from smudge.bank import BANK_DIR
from smudge.exams import load_exam
from smudge.quant import _FIRST, build, templates
from smudge.quant.kit import LICENCE, TEMPLATES

EACH = 3  # variants of every idea in the starter packs: one to meet, two for "one like this"


def pack(exam: str) -> dict[str, int]:
    """One file per question type. The same code always writes the same bytes. A question already in the bank stays, whatever topic its idea is in now."""
    out, folder, shipped = {}, BANK_DIR / exam, {}
    for path in sorted(folder.glob("quant-*.json")):
        for i in json.loads(path.read_text(encoding="utf-8"))["items"]:
            shipped.setdefault(i["family"], []).append(int(i["variant"]))
    for typ in dict.fromkeys(t.type for t in templates(exam)):
        items, letters = [], Counter()
        for t in templates(exam, typ):
            found: dict[str, dict] = {}
            for seed in shipped.get(t.family, []):
                item = build(t, seed, "original")
                assert item, f"{t.id} no longer makes shipped question {seed}"
                found[item["id"]] = item
                if isinstance(item["key"], str):
                    letters[item["key"]] += 1
            for seed in range(_FIRST if len(found) < EACH else 0):
                item = build(t, seed, "original")
                if item is None or item["id"] in found:
                    continue
                # Prefer the letter used least so far, but not forever.
                k = item["key"] if isinstance(item["key"], str) else None
                if k and seed < 400 and letters[k] > min(letters[c["id"]] for c in item["choices"]):
                    continue
                found[item["id"]] = item
                letters[k] += bool(k)
                if len(found) == EACH:
                    break
            items += found.values()
        name = f"quant-{typ.split('.')[1].replace('_', '-')}"
        title = load_exam(exam).type_by_id[typ]["name"]
        data = {"format": 1, "pack": f"{exam}-{name}", "exam": exam, "title": title, "licence": LICENCE, "passages": [], "items": items}
        path = folder / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        out[path.name] = len(items)
    for path in folder.glob("quant-*.json"):
        if path.name not in out:
            path.unlink()                   # its topic is gone from the map, and its questions are in the files above
    return out


def main(argv: list[str]) -> int:
    if argv[:1] == ["pack"]:
        for exam in argv[1:] or ["gre", "gmat", "sat", "act"]:
            print(exam, pack(exam))
    elif argv[:1] == ["list"] and len(argv) == 2:
        for t in templates(argv[1]):
            print(f"{t.type}.{t.subtype:24} {t.difficulty} {t.id}")
    elif argv[:1] == ["show"] and len(argv) > 1 and argv[1] in TEMPLATES:
        n, seed = int(argv[2]) if len(argv) > 2 else 1, 0
        while n:
            item = build(TEMPLATES[argv[1]], seed)
            seed += 1
            if item:
                print(json.dumps(item, ensure_ascii=False, indent=1))
                n -= 1
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
