"""Deal timed sections on a throwaway record and print each one's shape beside the maker's own: python scripts/print_shapes.py [exam ...] [--times 12] [--date 2027-08-07]"""
import argparse
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from smudge import sets, ways_run
from smudge.api.http import ApiError
from smudge.store import Store


def shape(cards, types):
    ps = {}
    for c in cards:
        if p := c["question"]["passage"]:
            ps.setdefault(p["id"], [p["kind"], 0])[1] += 1
    if ps and len(ps) < len(cards):
        alone = len(cards) - sum(n for _, n in ps.values())
        return f"{len(ps)} passages of {', '.join(str(n) + ('p' if k == 'paired' else '') for k, n in ps.values())}" + (f" and {alone} alone" if alone else "")
    mix = Counter(c["question"]["type"] for c in cards)
    typed = sum(c["question"]["response"]["kind"] == "number" for c in cards)
    return ", ".join(f"{types[t].split('.')[1]} {n}" for t, n in sorted(mix.items())) + (f"; typed {typed}" if typed else "") + (f"; pairs {sum(k == 'paired' for k, _ in ps.values())}" if ps else "")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("exams", nargs="*", default=["lsat", "gre", "gmat", "sat", "act", "mcat"])
    a.add_argument("--times", type=int, default=12)
    a.add_argument("--date", default="2026-12-30")
    o = a.parse_args()
    for exam in o.exams:
        with tempfile.TemporaryDirectory() as home:
            store = Store(Path(home))
            store.load_packs()
            store.set_profile(exam, test_date=o.date)
            with sets.opened(store, datetime.now(timezone.utc)) as rec:
                for s in rec.pack.sections:
                    for turn, b in enumerate(s["blocks"]):
                        print(f"\n{exam} {b['name']}\n  real: {b['questions']} questions, {b['minutes']} min. {(b.get('shape') or {}).get('says', '')}")
                        block, s["blocks"] = s["blocks"], [b]
                        for k in range(o.times):
                            v = sets.start_section(rec, section=s["id"], factor=1, request=f"{b['name']}{k}")
                            print(f"  {k + 1:>4}: {len(v['cards'])} questions, {round((v['section'] or {'seconds': 0})['seconds'] / 60, 1)} min. {shape(v['cards'], {t['id']: t['id'] for t in rec.pack.types})}")
                            if v["id"]:
                                sets.close(rec, v["id"])
                        s["blocks"] = block
                offer = ways_run.test_offer(rec)
                print(f"\n{exam} full test: {offer['sections']} sections, {offer['questions']} questions, {offer['minutes']} min, breaks {offer['breaks']}. Short of: {[(x['name'], x['left'], x['need']) for x in offer['short']] or 'nothing'}")
                for k in range(3):
                    try:
                        t = ways_run.build_test(rec, f"t{k}")["id"]
                    except ApiError as e:
                        print("  ", e.message)
                        break
                    t = rec.con.execute("SELECT * FROM tests WHERE id = ?", (t,)).fetchone()
                    print("  ", ", ".join(f"{p['name']} ({p['questions']})" for p in ways_run.test_out(rec, t)["sections"]), "| unscored:", [p["name"] for p in __import__("json").loads(t["sections_json"]) if p.get("unscored")])
                    ways_run.drop_test(rec, t["id"])


if __name__ == "__main__":
    main()
