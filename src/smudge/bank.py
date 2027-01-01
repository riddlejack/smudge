"""Question packs. `python -m smudge.bank check <file or folder>...` proves a pack is safe to ship.

A pack is one JSON file in data/bank/<exam>/: {format: 1, pack, exam, title, licence, passages: [], items: []}, or a word pack
with words: [] in place of items. Shapes are in docs/ITEMS.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from smudge.exams import ExamPack, ExamPackError, load_exam
from smudge.items import check_item, check_passage, content_hash, family_of

BANK_DIR = Path(__file__).resolve().parent / "data" / "bank"


def pack_files(paths: list[str] | None = None) -> list[Path]:
    out: list[Path] = []
    for p in [Path(x) for x in paths or []] or ([BANK_DIR] if BANK_DIR.is_dir() else []):
        out += sorted(p.rglob("*.json")) if p.is_dir() else [p]
    return out


def read_pack(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def check_words(words: Any) -> list[str]:
    out, seen = [], set()
    for i, w in enumerate(words if isinstance(words, list) else []):
        name = str(w.get("word") or "") if isinstance(w, dict) else ""
        if not name or not w.get("meaning") or not isinstance(w.get("examples"), list) or not w["examples"]:
            out.append(f"word {name or i}: needs word, meaning and examples")
        elif set(w) - {"word", "pos", "meaning", "examples", "near", "list", "rank"}:
            out.append(f"word {name}: unknown fields")
        if name.lower() in seen:
            out.append(f"word {name}: twice")
        seen.add(name.lower())
    return out


def _said(it: dict[str, Any]) -> Any:
    """The key in words, because the same question may list its choices in another order."""
    text, key = {c["id"]: c.get("text") for c in it.get("choices") or []}, it.get("key")
    if isinstance(key, str):
        return text.get(key, key)
    return sorted(str(text.get(k, k)) for k in key) if isinstance(key, list) else key


def _kin(a: str, b: str) -> bool:
    """Do these exams belong to one family?"""
    one, two = ((load_exam(e).about or {}).get("family") or {} for e in (a, b))
    return bool(one.get("id")) and one.get("id") == two.get("id")


def check_pack(data: Any, seen_ids: dict[str, str] | None = None, seen_text: dict[str, list[tuple[str, str, Any]]] | None = None) -> tuple[list[str], list[str]]:
    """(errors, warnings). An error blocks the pack. Pass the same two dicts across packs to catch repeats between them."""
    seen_ids, seen_text = {} if seen_ids is None else seen_ids, {} if seen_text is None else seen_text
    if not isinstance(data, dict) or data.get("format") != 1:
        return ["format must be 1"], []
    err = [f"{k} is missing" for k in ("pack", "exam", "title", "licence") if not data.get(k)]
    if err:
        return err, []
    try:
        exam: ExamPack = load_exam(data["exam"])
    except ExamPackError as exc:
        return [str(exc)], []
    if "words" in data:
        return check_words(data["words"]), []
    items, warn = data.get("items") or [], []
    if not items:
        err.append("items is empty")
    passages: dict[str, dict[str, Any]] = {}
    for p in data.get("passages") or []:
        problems = check_passage(p, exam)
        name = str(p.get("id")) if isinstance(p, dict) else "?"
        err += [f"{name}: {m}" for m in problems]
        if name in passages:
            err.append(f"{name}: passage id used twice")
        elif f"passage {name}" in seen_ids:                 # the later pack would put its text under the other one's questions
            err.append(f"{name}: passage id already used in {seen_ids[f'passage {name}']}")
        seen_ids[f"passage {name}"] = data["pack"]
        if not problems:
            passages[name] = p
    used = set()
    for it in items:
        name = str(it.get("id")) if isinstance(it, dict) else "?"
        problems = check_item(it, exam, passages)
        err += [f"{name}: {m}" for m in problems]
        if name in seen_ids:
            err.append(f"{name}: id already used in {seen_ids[name]}")
        seen_ids[name] = data["pack"]
        if problems:
            continue
        used.add(it.get("passage"))
        body = passages.get(it.get("passage") or "", {}).get("body") or ""
        h = content_hash(it, body)
        for other, its_exam, key in seen_text.get(h, []):                  # one question may serve two exams of a family, such as the UBE and the NextGen bar, under two ids
            if its_exam == it["exam"] or not _kin(its_exam, it["exam"]):
                err.append(f"{name}: same question as {other}")
            elif key != _said(it):
                err.append(f"{name}: same question as {other}, with another key")
        seen_text.setdefault(h, []).append((name, it["exam"], _said(it)))
    warn += [f"{p}: no question uses this passage" for p in passages if p not in used]
    warn += balance([i for i in items if isinstance(i, dict)])
    return err, warn


def balance(items: list[dict[str, Any]]) -> list[str]:
    """Ways a pack gives the answer away: a favourite letter, or the longest choice being right."""
    out, groups = [], defaultdict(list)
    for i in items:
        if (i.get("response") or {}).get("kind") == "one" and i.get("choices"):
            groups[len(i["choices"])].append(i)
    for n, group in groups.items():
        if len(group) < 20 or any(len({c["id"] for c in i["choices"]}) != n for i in group):
            continue
        fixed = [i for i in group if not str(i.get("type", "")).endswith("data_sufficiency")]
        for letter, k in Counter(i["key"] for i in fixed).items():
            if len(fixed) >= 20 and not 0.5 / n <= k / len(fixed) <= 1.6 / n:
                out.append(f"key {letter} is right {k} of {len(fixed)} times")
        longest = sum(max(i["choices"], key=lambda c: len(c["text"]))["id"] == i["key"] for i in fixed)
        if fixed and longest / len(fixed) > 1.5 / n:
            out.append(f"the longest choice is right {longest} of {len(fixed)} times")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m smudge.bank")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, about in (("check", "check packs, exit 1 on any error"), ("count", "questions and families per topic")):
        s = sub.add_parser(name, help=about)
        s.add_argument("paths", nargs="*", help="files or folders (default: every pack in the package)")
        if name == "check":
            s.add_argument("--strict", action="store_true", help="warnings fail too")
    a = p.parse_args(argv)
    files = pack_files(a.paths)
    if a.cmd == "count":
        n, fam = Counter(), defaultdict(set)
        for f in files:
            d = read_pack(f)
            bodies = {x["id"]: x.get("body") or "" for x in d.get("passages") or []}
            for i in d.get("items") or []:
                topic = f"{i['exam']:5} {i['type']}" + (f".{i['subtype']}" if i.get("subtype") else "")
                n[topic] += 1
                fam[topic].add(family_of(i, bodies.get(i.get("passage"), "")))
        for topic in sorted(n):
            print(f"{topic:60} {n[topic]:5} questions {len(fam[topic]):5} families")
        return 0
    bad, ids, text = 0, {}, {}
    for f in files:
        try:
            data = read_pack(f)
            err, warn = check_pack(data, ids, text)
        except (OSError, ValueError) as exc:
            data, err, warn = {}, [str(exc)], []
        for m in err:
            print(f"{f.name}: ERROR {m}")
        for m in warn:
            print(f"{f.name}: warning {m}")
        bad += bool(err) or (a.strict and bool(warn))
        if not err:
            print(f"{f.name}: ok, {len(data.get('items') or data.get('words') or [])} {'words' if 'words' in data else 'questions'}")
    if not files:
        print("No packs found.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
