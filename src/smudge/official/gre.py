"""ETS practice tests published as Word files for screen readers. Three files make one test: quant, verbal and answer key.

Formulas are pictures followed by the same maths in words (green). Words become TeX; if they cannot, the picture is shown.
Every key is printed as a letter and its text, so each one is checked against the choice it names.
"""
from __future__ import annotations

import re
from typing import Any

from smudge.exams import load_exam
from smudge.official.common import Parsed, Unreadable, alt, image_url, publisher_key, safe, words
from smudge.official.docx import Docx, NotWord, Para, Run
from smudge.official.spoken import number, tex

SPOKEN = "#538135"
MINUTES = {"2": 21, "3": 28, "4": 24, "5": 32}
LETTERS = "ABCDEFGHI"
SLOTS = ("i", "ii", "iii")
TELLS = re.compile(r"This question (has|does not have)|Select and indicate|Indicate (your|one answer|which sentence)|From the answer choices given|Now listen to"
                   r"|To answer this question, enter|The answer space is preceded|\(?This question|Consider each of the")
# Our own reading of what each question tests, one letter per question. ETS does not say. The xy-plane is algebra, as in ETS's outline.
KINDS = {"A": "quant.algebra", "G": "quant.geometry", "N": "quant.arithmetic", "D": "quant.data_analysis", "P": "quant.word_problems"}
QUANT_TYPES = {
    "gre-ets-pt1": {"4": "GPGGDAGNPNPDDNP", "5": "NDGDAAPNGPAADDDDANPA"},
    "gre-ets-pt3": {"4": "GNGADAPDAAPNDGP", "5": "GAANGANPPAGNDDDADAAD"},
}


def _gather(runs: list[Run], store: "_Images") -> str:
    """Runs as Markdown. Neighbours with the same look are joined first, so bold never breaks in the middle of a phrase."""
    out, i = "", 0
    while i < len(runs):
        r = runs[i]
        if r.image:
            said, j = "", i + 1
            while j < len(runs) and not runs[j].image and (SPOKEN in runs[j].look or not runs[j].text.strip()):
                said, j = said + runs[j].text, j + 1
            m = re.fullmatch(r"\s*(.*?)([?.,]?)\s*", said, re.S)
            if m and m[1]:
                t = tex(m[1])
                out += " " if re.search(r"\w$", out) else ""
                tail = " " if said[-1:].isspace() else ""
                out += (f"${t}$" if t else store.inline(r, m[1])) + m[2] + tail
                i = j
                continue
            out += store.block(r)
            i += 1
            continue
        look = r.look & {"b", "i"}
        text, j = r.text, i + 1
        while j < len(runs) and not runs[j].image and runs[j].look & {"b", "i"} == look:
            text, j = text + runs[j].text, j + 1
        i = j
        core = text.strip()
        if not core or not look or not re.search(r"\w", core):
            out += safe(text)
            continue
        mark = "**" if "b" in look else "*"
        lead, trail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        out += f"{lead}{mark}{safe(core)}{mark}{trail}"
    return re.sub(r"[ \t\u00a0]+", " ", out).strip()


class _Images:
    def __init__(self, doc: Docx, source: str, prefix: str):
        self.doc, self.source, self.prefix = doc, source, prefix
        self.files: dict[str, bytes] = {}
        self.describe = ""

    def _keep(self, r: Run) -> str:
        name = f"{self.prefix}-{(r.image or '').rsplit('/', 1)[-1]}"
        self.files[name] = self.doc.image(r.image or "")
        return image_url(self.source, name)

    def inline(self, r: Run, said: str) -> str:
        return f"![{alt(said)}]({self._keep(r)})"

    def block(self, r: Run) -> str:
        if min(r.size) < 45 or r.alt == "ETS GRE Logo":
            return ""
        return f"\n\n![{alt(self.describe) or 'Figure'}]({self._keep(r)})\n\n"


def _describe(paras: list[Para]) -> tuple[list[Para], str]:
    """Take the 'Begin skippable …' parts out. The figure's description becomes the picture's alternative text."""
    keep: list[Para] = []
    said: list[str] = []
    inside = False
    for p in paras:
        if re.match(r"Begin skippable", p.text, re.I):
            inside = True
        elif re.match(r"End skippable", p.text, re.I):
            inside = False
        elif inside:
            said.append(p.text)
            if any(r.image and min(r.size) >= 45 for r in p.runs):
                keep.append(Para(runs=[r for r in p.runs if r.image]))
        else:
            keep.append(p)
    return keep, " ".join(x for x in said if x and "Answer Choices in Context" not in x)[:1500]


def _numbers(text: str) -> list[int]:
    m = re.search(r"Questions? (\d+)(?: (through|and) (\d+))?", text)
    if not m:
        return []
    a = int(m[1])
    return list(range(a, int(m[3]) + 1)) if m[3] else [a]


def _split(doc: Docx) -> dict[str, dict[str, Any]]:
    """{'2': {'n': 15, 'q': {1: [paras]}, 'shared': [([1, 2], [paras])]}}"""
    out: dict[str, dict[str, Any]] = {}
    sec: dict[str, Any] | None = None
    bucket: list[Para] | None = None
    for p in doc.paras:
        t = p.text
        head = p.style.startswith("Heading")
        m = re.match(r"Section ([2-5])\s*[\u2013\u2014-]", t)
        if m and head:
            sec = out.setdefault(m[1], {"n": 0, "q": {}, "shared": []})
            bucket = None
            continue
        if sec is None:
            continue
        m = re.fullmatch(r"(\d+) Questions\.?", t)
        if m and not sec["q"]:
            sec["n"] = int(m[1])
            continue
        m = re.fullmatch(r"Question (\d+)\.?", t)
        if m:
            bucket = sec["q"].setdefault(int(m[1]), [])
            continue
        if head and re.match(r"(Passage for )?Questions? \d+", t) and not re.match(r"Questions \d+ through \d+ have", t):
            bucket = []
            sec["shared"].append((_numbers(t), bucket))
            continue
        if head and not re.match(r"Quantity|Begin|End|Answer Choices", t, re.I) or re.match(r"(Each of the following|Questions \d+ through \d+ have|This is the end|For each of Questions)", t):
            bucket = None
        if bucket is not None:
            bucket.append(p)
    return out


def _keys(doc: Docx) -> dict[str, dict[int, dict[str, Any]]]:
    out: dict[str, dict[int, dict[str, Any]]] = {}
    for s, sec in _split(doc).items():
        for n, paras in sec["q"].items():
            k: dict[str, Any] = {"letters": {}, "blanks": {}, "value": None, "context": ""}
            for p in paras:
                said = "".join(r.text for r in p.runs).replace("\u00a0", " ")
                t = p.text
                if t.startswith("Answer in Context:"):
                    k["context"] = t.split(":", 1)[1].strip()
                elif m := re.match(r"Blank (\d): ([A-I])\. (.*)", t):
                    k["blanks"][int(m[1])] = (m[2], m[3])
                elif m := re.match(r"(?:Answer: )?(?:Choice )?([A-I])\. (.*)", t):
                    k["letters"][m[1]] = (m[2], p)
                elif m := re.search(r"[Tt]he answer to question \d+ is\s+(.*?)\.?\s*$", said):
                    k["value"] = number(m[1])
            out.setdefault(s, {})[n] = k
    return out


def parse(files: dict[str, bytes], source: str, name: str, url: str) -> Parsed:
    """files: {'quant': bytes, 'verbal': bytes, 'key': bytes}"""
    try:
        docs = {k: Docx(v) for k, v in files.items()}
    except NotWord as e:
        raise Unreadable("That is not a Word file.") from e
    out = Parsed(source, "gre", name)
    keys = _keys(docs["key"])
    src = {"name": f"ETS, {name}", "url": url, "licence": "\u00a9 ETS. For your own practice.", "origin": "official"}
    for which, section in (("verbal", "verbal"), ("quant", "quant")):
        store = _Images(docs[which], source, which)
        for s, sec in _split(docs[which]).items():
            if not sec["q"]:
                continue
            ids = []
            out.expected += sec["n"]
            shared = {n: k for k, (ns, _) in enumerate(sec["shared"]) for n in ns}
            for n in range(1, sec["n"] + 1):
                qid = f"{source}-s{s}-q{n:02d}"
                key = keys.get(s, {}).get(n)
                if n not in sec["q"] or not key:
                    out.dropped.append({"question": qid, "why": "not found in the file" if key else "no key in the file"})
                    continue
                paras, said = _describe(sec["q"][n])
                pid, before = None, ""
                if n in shared:
                    ns, body = sec["shared"][shared[n]]
                    lead, about = _describe(body)
                    store.describe = about
                    text = "\n\n".join(x for x in (_gather(p.runs, store) for p in lead) if x)
                    text = re.sub(r"\*\*\{(.+?)\}\*\*", r"**\1**", text, flags=re.S)       # the words a question asks about
                    if section == "verbal" or len(ns) > 1:
                        pid = f"{source}-s{s}-p{shared[n] + 1}"
                        if not any(p["id"] == pid for p in out.passages):
                            out.passages.append({"id": pid, "exam": "gre", "kind": "prose", "title": None, "body": text or about, "parts": [], "source": src})
                    else:
                        before = text or about
                store.describe = said
                it = _question(paras, section, key, store)
                if isinstance(it, str):
                    out.dropped.append({"question": qid, "why": it})
                    continue
                if before:
                    it["stem"] = f"{before}\n\n{it['stem']}"
                if section == "quant":
                    it["type"] = KINDS[QUANT_TYPES.get(source, {}).get(s, "").ljust(n, "P")[n - 1]]
                elif pid:
                    it["type"] = "verbal.rc"
                out.items.append({"id": qid, "exam": "gre", "section": section, "difficulty": 2, "difficulty_basis": "guess", "passage": pid,
                                  "source": src | {"ref": f"Section {s}, question {n}"}} | it)
                ids.append(qid)
            half = "1" if s in "24" else "2"
            out.sections.append({"id": f"s{s}", "section": section, "name": f"{section.title()} {half}", "minutes": MINUTES[s], "question_ids": ids})
        out.images |= store.files
    if not out.expected:
        raise Unreadable("No test sections were found in those files.")
    return out.finish(load_exam("gre"))


def _question(paras: list[Para], section: str, key: dict[str, Any], store: _Images) -> dict[str, Any] | str:
    """One item without its id, or why it cannot be read."""
    lines: list[str] = []
    listed: list[str] = []
    slots: list[dict[str, Any]] = []
    all_apply = False
    for p in paras:
        t = p.text
        if not t and not any(r.image for r in p.runs):
            continue
        if re.search(r"[Ss]elect all (the answer choices )?that apply", t):
            all_apply = True
        if TELLS.match(t):
            continue
        if p.item:
            listed.append(_gather(p.runs, store))
            continue
        groups = re.findall(r"\{\s*([A-I]\. .*?)\}", t)
        if groups:                                      # the second reading, with the options in place of each blank
            for g in groups:
                opts = re.findall(r"([A-I])\.\s+(.*?)(?=,\s*[A-I]\.\s|$)", g)
                slots.append({"id": SLOTS[len(slots)], "choices": [{"id": a, "text": safe(b.strip())} for a, b in opts]})
            continue
        lines.append(_gather(p.runs, store))
    stem = "\n\n".join(lines).strip()
    q = {k: next((x.split(":", 1)[1].strip() for x in lines if x.startswith(f"Quantity {k}:")), None) for k in "AB"}
    if q["A"] and q["B"]:
        rest = "\n\n".join(x for x in lines if not x.startswith("Quantity "))
        stem = f"{rest}\n\n| Quantity A | Quantity B |\n|:-:|:-:|\n| {q['A']} | {q['B']} |".strip()
    stem = re.sub(r"\n{3,}", "\n\n", stem)
    blank = r"(?:\*\*)?\\?\{(?:\*\*)?\s*(?:\*\*)?BLANK(?:\*\*)?\s*(?:\*\*)?\\?\}(?:\*\*)?"
    blanks = len(re.findall(blank, stem))
    choices = [{"id": LETTERS[i], "text": x} for i, x in enumerate(listed)]
    base: dict[str, Any] = {"type": "verbal.rc", "choices": choices}

    if slots:
        if blanks != len(slots) or set(key["blanks"]) != set(range(1, len(slots) + 1)):
            return f"{blanks} blanks, {len(slots)} groups of choices, {len(key['blanks'])} answers"
        for i in range(blanks):
            stem = re.sub(blank, "{{" + SLOTS[i] + "}}", stem, count=1)
        k = {}
        for i, s in enumerate(slots):
            letter, text = key["blanks"][i + 1]
            if words(next((c["text"] for c in s["choices"] if c["id"] == letter), "")) != words(text):
                return f"the key says {letter}, {text!r}, which is not that choice"
            k[s["id"]] = letter
        said = ", ".join(key["blanks"][i + 1][1] for i in range(blanks))
        return base | {"type": "verbal.tc_multi", "choices": [], "response": {"kind": "blanks", "slots": slots}, "stem": stem, "key": k} | publisher_key("ETS", said, safe(key["context"]))
    if blanks:
        stem = re.sub(blank, "\\_\\_\\_\\_\\_\\_", stem)
        base["type"] = "verbal.se" if len(choices) == 6 else "verbal.tc_single"
    if not choices:
        if not key["value"]:
            return "no choices and no number in the key"
        frac = "/" in key["value"]
        return base | {"response": {"kind": "number", "form": "fraction" if frac else "decimal"}, "stem": stem, "key": {"value": key["value"]}} | publisher_key("ETS", key["value"])
    for letter, (text, para) in key["letters"].items():
        mine = next((c["text"] for c in choices if c["id"] == letter), None)
        theirs = re.sub(r"^(answer)?(choice)?[a-i]\.", "", words(_gather(para.runs, store)))
        if mine is None or not words(mine) or not (words(mine).startswith(theirs) or theirs.endswith(words(mine))):
            return f"the key says {letter}, {text!r}, but that choice is {mine!r}"
    letters = sorted(key["letters"])
    if not letters:
        return "no answer in the key"
    if base["type"] == "verbal.se":
        base |= {"response": {"kind": "many", "pick": 2}, "directions": "Pick two answers that give the sentence the same meaning.", "key": letters}
    elif all_apply:
        base |= {"response": {"kind": "many"}, "directions": "Select all that apply.", "key": letters}
    elif len(letters) == 1:
        base |= {"response": {"kind": "one"}, "key": letters[0]}
    else:
        return f"{len(letters)} answers to a question that takes one"
    return base | {"stem": stem} | publisher_key("ETS", " and ".join(letters), safe(key["context"]))
