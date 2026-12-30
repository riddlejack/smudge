"""Draw LSAT questions for a strong scorer to check: python3 tools/question_check.py OUT.json

A fair draw, not a pick of the best: the seed is fixed, topics come up as often as on the test, and only our own questions are used."""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src/smudge/data"
LR = 35
draw = random.Random(1228)
items, passages = [], {}
for f in sorted((ROOT / "bank/lsat").glob("*.json")):
    d = json.loads(f.read_text())
    items += d["items"]
    passages |= {p["id"]: p for p in d.get("passages", [])}
assert all(i["source"]["origin"] == "original" for i in items) and all(p["source"]["origin"] == "original" for p in passages.values())
types = {t["id"]: t for t in json.loads((ROOT / "exams/lsat/types.json").read_text())["types"]}
lr = [t for t in types.values() if t["section"] == "lr"]
total = sum(t["test_weight"] for t in lr)
share = {t["id"]: LR * t["test_weight"] / total for t in lr}
take = {k: max(1, int(v)) for k, v in share.items()}
for k in sorted(share, key=lambda k: take[k] - share[k]):
    if sum(take.values()) < LR:
        take[k] += 1
picked = [i for k, n in take.items() for i in draw.sample([x for x in items if x["type"] == k], n)][:LR]
draw.shuffle(picked)
sets = {k: [i for i in items if i.get("passage") == k] for k in passages}
prose = draw.choice(sorted(k for k, v in sets.items() if len(v) == 8 and passages[k]["kind"] == "prose"))
pair = draw.choice(sorted(k for k, v in sets.items() if len(v) == 7 and passages[k]["kind"] == "paired"))
parts = [{"lr": picked[:18], "passage": passages[prose], "rc": sets[prose]}, {"lr": picked[18:], "passage": passages[pair], "rc": sets[pair]}]
for p in parts:
    for i in p["lr"] + p["rc"]:
        i["topic"] = types[i["type"]]["name"]
assert sum(len(p["lr"]) + len(p["rc"]) for p in parts) == 50
Path(sys.argv[1]).write_text(json.dumps(parts, ensure_ascii=False))
print({k: v for k, v in take.items()}, prose, pair, [i["id"] for i in picked][:3])
