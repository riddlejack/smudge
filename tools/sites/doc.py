"""Writes docs/SITES.md from src/smudge/data/sites.json: `python tools/sites/doc.py`."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WAY = {"file": "File", "paste": "Paste", "shots": "Screenshot", "extension": "Extension", "type": "Type totals"}
GROUPS = (("LSAT", {"lsat"}), ("GRE and GMAT", {"gre", "gmat"}), ("SAT and ACT", {"sat", "act"}), ("MCAT", {"mcat"}), ("CFA", {"cfa"}), ("CPA", {"cpa"}), ("SIE and Series 7, 63, 65, 66", {"sie", "series-7"}))
SAID = {"forbidden": "Forbids it", "silent": "Does not mention it", "allowed": "Allows it", "unknown": "Not read"}


def cell(s: object) -> str:
    return " ".join(str(s or "").split()).replace("|", "\\|")


def main() -> str:
    d = json.loads((ROOT / "src/smudge/data/sites.json").read_text(encoding="utf-8"))
    sites = d["sites"]
    n = lambda w: sum(w in s["ways"] for s in sites)  # noqa: E731
    ext = ", ".join(s["name"] for s in sites if "extension" in s["ways"])
    out = ["# Prep sites: getting your own results out", "",
           f"{len(sites)} sites, checked {d['checked']}. **Judged from public pages only: no site has been tried with a real account.** \"Forbids it\" is our plain reading of the terms, not legal advice.", "",
           "Written from `src/smudge/data/sites.json` by `python tools/sites/doc.py`. Change the data, not this page.", "",
           "## Is an extension needed?", "",
           f"No. Paste, a file or typed totals cover every site here, and a site that is not here. The extension only saves some copying, on the {n('extension')} sites whose terms we read and found no limit on it: {ext}. "
           "Most big sites forbid automated reading, and several forbid screenshots or copying too. There you type right and total by topic; next time you type the new totals and only the difference is added.", "",
           f"Ways in: file {n('file')}, paste {n('paste')}, screenshot {n('shots')}, extension {n('extension')}, typing all {len(sites)}.", ""]
    for title, exams in GROUPS:
        out += [f"## {title}", "", "| Site | Ways in, best first | Comes across | Does not | Terms on automated reading |", "|---|---|---|---|---|"]
        for s in sites:
            if exams & set(s["exams"]):
                t = s["terms"][0]
                terms = SAID[t["automated"]] + (f" ([terms]({t['url']}){', dated ' + cell(t['updated']) if t.get('updated') else ''})" if t.get("url") else "")
                out.append(f"| [{cell(s['name'])}]({s['url']}) | {', '.join(WAY[w] for w in s['ways'])} | {cell('; '.join(s['comes']))} | {cell('; '.join(s['missing']))} | {terms} |")
        out.append("")
    out += ["## Evidence", ""]
    for s in sites:
        out += [f"### {s['name']}", ""]
        if s["why"]:
            out += [s["why"], ""]
        for g in s["gets"]:
            out.append(f"- **{cell(g['what'])}** ({g['form']}; {g['certainty']}{', ' + cell(g['evidence_date']) if g.get('evidence_date') else ''}). {cell(g['looks'])}" + (f" [Source]({g['evidence']})" if str(g.get("evidence") or "").startswith("http") else ""))
        for t in s["terms"]:
            out.append(f"- Terms{'' if t['read'] else ' (we could not read them)'}: " + (f"\"{cell(t['quote'])}\"" if t.get("quote") else "no clause quoted") + (f" [Source]({t['url']})" if t.get("url") else "") + (f" {cell(t['note'])}" if t.get("note") else ""))
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    (ROOT / "docs/SITES.md").write_text(main(), encoding="utf-8")
