"""ACT practice booklets: English, math, reading, science, the key and the score tables in one PDF.

The page is read as strips: what lies between one question or choice and the next. Within a strip, plain lines become text, and anything else
(graphs, tables, stacked fractions, roots) becomes a picture of that part of the page, so nothing printed is lost or guessed at.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from smudge.exams import load_exam
from smudge.official.common import Parsed, Unreadable, alt, image_url, paragraphs, publisher_key, safe
from smudge.official.pdf import Box, Glyph, Line, NotPdf, Page, Pdf, opened

TESTS = {"1": ("english", "English", 35, 50), "2": ("math", "Math", 50, 45), "3": ("reading", "Reading", 40, 36), "4": ("science", "Science", 40, 40)}
CATEGORY = {"POW": "english.production", "KLA": "english.knowledge_language", "CSE": "english.conventions", "N": "math.number", "A": "math.algebra", "F": "math.functions",
            "G": "math.geometry", "S": "math.statistics", "KID": "reading.key_ideas", "CS": "reading.craft_structure", "IKI": "reading.integration",
            "IES": "math.essential", "IOD": "science.interpretation", "SIN": "science.investigation", "EMI": "science.evaluation"}
TOP, FOOT = 74, 738
FOOTER = re.compile(r"GO ON TO|END OF TEST|STOP\b|DO NOT (TURN|RETURN)|DO YOUR FIGURING|FOR THE PREVIOUS")
STACKED = re.compile("[_\u221a\u203e\u23aa\u27f6\u21bb\u239b-\u23b3\ue000-\uf8ff]")


@dataclass
class Strip:
    page: int
    x0: float
    x1: float
    y0: float
    y1: float
    column: int = 0


def _merge(boxes: list[Box], gap: float) -> list[Box]:
    out: list[Box] = []
    for b in sorted(boxes, key=lambda b: b[1]):
        for i, o in enumerate(out):
            if b[1] <= o[3] + gap and b[0] <= o[2] + gap and o[0] <= b[2] + gap:
                out[i] = (min(b[0], o[0]), min(b[1], o[1]), max(b[2], o[2]), max(b[3], o[3]))
                break
        else:
            out.append(b)
    return out if len(out) == len(boxes) else _merge(out, gap)


class _Reader:
    def __init__(self, pdf: Pdf, out: Parsed):
        self.pdf, self.out, self.count = pdf, out, 0
        self.numbered: dict[int, int] = {}                      # reading passages: line -> the number printed beside it

    # ---- lines, with raised and lowered characters put back on the line they belong to ----
    def lines(self, s: Strip) -> list[Line]:
        rows = [ln for ln in self.pdf.page(s.page).lines((s.x0, s.y0, s.x1, s.y1), s.column) if not FOOTER.match(ln.text)]
        full = [r for r in rows if r.size >= 7.8]
        for r in rows:
            if r.size >= 7.8:
                continue
            near = [f for f in full if -6 < r.base - f.base < 4 and f.x0 - 2 < r.x0 < f.x1 + 12]
            if near:
                best = min(near, key=lambda f: abs(f.base - r.base))
                best.glyphs = sorted(best.glyphs + r.glyphs, key=lambda g: g.x0)
            else:
                full.append(r)
        return sorted(full, key=lambda r: r.base)

    @staticmethod
    def raised(line: Line) -> Any:
        base, size = line.base, line.size

        def look(g: Glyph) -> str:
            return "" if g.size > size * 0.8 or abs(g.base - base) < 1 else "^" if g.base < base else "_"
        return look

    def text(self, lines: list[Line], leading: float = 10.0, extra: Any = None) -> str:
        if not lines:
            return ""
        looks = {id(g): look(g) for ln in lines for look in [self.raised(ln)] for g in ln.glyphs}
        return paragraphs(lines, leading, lambda g: (extra(g) if extra else "") + looks[id(g)])

    def picture(self, s: Strip, said: str) -> str:
        p = self.pdf.page(s.page)
        inside = [(g.x0, g.y0, g.x1, g.y1) for g in p.glyphs if s.x0 <= g.x0 <= s.x1 and s.y0 <= g.base <= s.y1]
        inside += [(max(b[0], s.x0), max(b[1], s.y0), min(b[2], s.x1), min(b[3], s.y1)) for b in p.marks + p.rules if b[0] < s.x1 and b[2] > s.x0 and b[1] < s.y1 and b[3] > s.y0]
        if not inside:
            return ""
        box = (min(b[0] for b in inside) - 4, min(b[1] for b in inside) - 1.5, max(b[2] for b in inside) + 4, max(b[3] for b in inside) + 1.5)
        if box[3] - box[1] < 10:                                # a stray stroke from the line above or below
            return ""
        self.count += 1
        name = f"p{s.page + 1}-{self.count}.png"
        self.out.images[name] = self.pdf.crop(s.page, box)
        return f"![{alt(said)[:600] or 'Figure'}]({image_url(self.out.id, name)})"

    def flow(self, strips: list[Strip], skip: int = 0, passage: bool = False) -> str:
        """Markdown for these strips. `skip` characters at the start (a question number or a choice letter) are left out."""
        out: list[str] = []
        for k, s in enumerate(strips):
            p = self.pdf.page(s.page)
            end_of = [ln.top - 2 for ln in p.lines((s.x0, s.y0, s.x1, s.y1)) if FOOTER.match(ln.text) or re.match(r"DO NOT|.*ANY OTHER TEST", ln.text)]
            s = Strip(s.page, s.x0, s.x1, s.y0, min([s.y1, *end_of]), s.column)
            lines = self.lines(s)
            while skip and len(lines) > 1 and s.y1 - lines[-1].base < 17 and (lines[-1].size < 7.8 or not re.search(r"[A-Za-z0-9]", lines[-1].text)):
                s.y1 = min(lines.pop().top, s.y1) - 1           # the bar of a root, or a raised 2, that belongs to what comes next
            start = s.x0
            if not k and skip:                                  # a stacked fraction can sit above the line the letter is on
                for i, ln in enumerate(lines[:4]):
                    if ln.glyphs[0].bold and re.match(r"\w{1,2}\.", ln.text):
                        start = ln.glyphs[skip - 1].x1 + 1
                        lines[i] = Line(ln.glyphs[skip:], s.page, s.column)
                        break
                lines = [ln for ln in lines if ln.glyphs]
            if not lines and not p.marks:
                continue
            drawn = _merge([b for b in p.marks + p.rules if b[0] < s.x1 and b[2] > s.x0 and b[1] < s.y1 and b[3] > s.y0 and b[1] > TOP - 8 and b[3] < FOOT + 2 and not (skip and b[1] > s.y1 - 9 and b[3] - b[1] < 4)], 10)
            left = min((ln.x0 for ln in lines), default=s.x0)
            kinds: list[str] = []
            inline = False
            for i, ln in enumerate(lines):
                hard = any(STACKED.match(g.c) or "PiLT" in g.font or 7.8 <= g.size < 9.4 and not passage for g in ln.glyphs) or ln.text.count("\ufffd")
                tight = any(abs(o.base - ln.base) < 8.5 for o in lines if o is not ln) or any(o.size < 7.8 for o in (ln,))
                on = any(b[1] - 4 < ln.base and ln.top < b[3] + 2 and b[0] < ln.x1 and ln.x0 < b[2] for b in drawn)
                body = ln.x0 <= left + 26 and ln.x1 - ln.x0 > (s.x1 - s.x0) * 0.55 or bool(kinds) and kinds[-1] == "text" and ln.x0 <= left + 3 and ln.base - lines[i - 1].base < 13
                inline |= bool(hard or tight) and not on
                kinds.append("pic" if hard or tight or on else "text" if body else "label")
            if inline and not passage:                          # one stacked formula: show the whole question as printed, not half and half
                kinds = ["pic"] * len(lines)
            for step in (range(len(lines)), range(len(lines) - 1, -1, -1)):         # labels beside a drawing belong to it
                for i in step:
                    if kinds[i] == "label" and any(0 <= j < len(lines) and kinds[j] == "pic" and abs(lines[j].base - lines[i].base) < 26 for j in (i - 1, i + 1)):
                        kinds[i] = "pic"
                    if kinds[i] == "label" and any(b[1] - 26 < lines[i].base < b[3] + 26 for b in drawn if b[3] - b[1] > 20):
                        kinds[i] = "pic"
            i, y = 0, s.y0
            while i <= len(lines):
                j = i
                while j < len(lines) and kinds[j] != "pic":
                    j += 1
                block = lines[i:j]
                # Drawings with no text line of their own still sit between two lines of text.
                cuts = [b for b in drawn if not any(b[1] - 4 < ln.base and ln.top < b[3] + 2 for ln, kd in zip(lines, kinds) if kd == "pic")]
                chunk: list[Line] = []
                for ln in block:
                    while cuts and cuts[0][3] <= ln.top + 3 and (not chunk or cuts[0][1] > chunk[-1].base - 2):
                        out += [self.text(chunk)] if chunk else []
                        chunk = []
                        out.append(self.picture(Strip(s.page, s.x0, s.x1, cuts[0][1] - 2, cuts[0][3] + 2), "Figure"))
                        cuts.pop(0)
                    chunk.append(ln)
                    y = ln.bottom + 1
                out += [self.text(chunk)] if chunk else []
                m = j
                while m < len(lines) and kinds[m] == "pic":
                    m += 1
                end = lines[m].top - 1 if m < len(lines) else s.y1
                if m > j or (j == len(lines) and any(b[1] >= y - 3 for b in cuts)):
                    first = Strip(s.page, s.x0, s.x1, y, end)
                    first.x0 = max(first.x0, start)
                    out.append(self.picture(first, " ".join(ln.text for ln in lines[j:m])))
                if m >= len(lines):
                    break
                y, i = end, m
        return "\n\n".join(x for x in out if x)


def _strips(p: Page, wide_figures: bool) -> list[Strip]:
    """The page in reading order: left column, right column, with anything drawn across both read on its own."""
    mid = p.width / 2
    cols = lambda a, b: [Strip(p.number, 36, mid - 1, a, b, 0), Strip(p.number, mid - 1, p.width - 30, a, b, 1)]     # noqa: E731
    if not wide_figures:
        return cols(TOP, FOOT)
    across = _merge([b for b in p.marks + p.rules if TOP < b[1] and b[3] < FOOT and b[0] < mid - 24 and b[2] > mid + 24 and not (b[2] - b[0] > 500 and b[3] - b[1] < 4)], 20)
    single = lambda ln: all(b.x0 - a.x1 < 18 for a, b in zip(ln.glyphs, ln.glyphs[1:]))        # noqa: E731  two columns read as one line have a gap
    out, y = [], float(TOP)
    for b in across:
        above = [ln for ln in p.lines((0, y, p.width, b[1])) if b[1] - ln.base < 24 and ln.x0 < mid - 5 < mid + 5 < ln.x1 and single(ln)]
        below = [ln for ln in p.lines((0, b[3], p.width, FOOT)) if ln.base - b[3] < 30 and abs((ln.x0 + ln.x1) / 2 - mid) < 30 and single(ln)]
        a, z = min([b[1] - 2, *(ln.top - 2 for ln in above)]), max([b[3] + 2, *(ln.bottom + 2 for ln in below)])
        out += cols(y, a) + [Strip(p.number, 36, p.width - 30, a, z, 2)]
        y = z
    return out + cols(y, FOOT)


def _cut(strips: list[Strip], start: tuple[int, float], end: tuple[int, float] | None) -> list[Strip]:
    """From (strip, y) up to (strip, y)."""
    last = end or (len(strips) - 1, strips[-1].y1)
    out = []
    for i in range(start[0], last[0] + 1):
        s = strips[i]
        a, b = start[1] if i == start[0] else s.y0, last[1] if i == last[0] else s.y1
        if b - a > 2:
            out.append(Strip(s.page, s.x0, s.x1, a, b, s.column))
    return out


def _scan(r: _Reader, strips: list[Strip], letters: bool = True) -> list[tuple[str, str, tuple[int, float], int]]:
    """Every place something starts: ('q', '12', where, characters to skip), ('c', 'A', …) or ('p', 'II', …)."""
    out = []
    n, met = 0, set()                                           # the last questions of an English passage run across, not down: 34, 33, 35
    for i, s in enumerate(strips):
        edge = {0: 42, 1: 318, 2: 36}[s.column]
        rows = r.lines(s)
        drawn = _merge([b for b in r.pdf.page(s.page).marks if s.x0 < b[0] and b[2] < s.x1 + 6 and s.y0 <= b[1] and b[3] < s.y1], 1)
        floor = 0.0                                             # the last question or letter above this line
        for ln in rows:
            g = ln.glyphs
            own = [o for o in rows if 0 <= ln.base - o.base < 8.5 and (o is ln or o.x0 > g[0].x1)]
            above = max((o.base for o in rows if o.base < min(x.base for x in own)), default=0.0)
            top = max(min(o.top for o in own) - 1.5, above + 3)     # a raised 7 can reach above the line before it
            t = ln.text
            if re.match(r"[A-DF-HJ]\.(\s|$)", t) and g[0].bold:        # a small drawing beside a letter often starts higher than the letter
                top = min([top, *(b[1] - 1.5 for b in drawn if floor < b[1] < top and b[3] > ln.top and b[0] > g[0].x1)])
                floor = ln.base
            m = re.match(r"(\d{1,2})\.(?=\s|$)", t)
            if m and g[0].bold and int(m[1]) not in met and abs(int(m[1]) - n - 1) < 7 and ln.x0 - edge < 12:
                n = max(n, int(m[1]))
                met.add(int(m[1]))
                out.append(("q", m[1], (i, top), len(m[1]) + 1))
                continue
            m = re.match(r"([A-DF-HJ])\.(?=\s|$)", t)
            if m and g[0].bold and letters and ln.x0 - edge < 30:
                out.append(("c", m[1], (i, top), 2))
                continue
            m = re.match(r"(?:PASSAGE|Passage) ([IVX]+)$", t)
            if m and g[0].bold:
                out.append(("p", m[1], (i, ln.top - 1.5), 0))
    return out


def _under(p: Page) -> tuple[Any, set[int]]:
    """Which question an underlined word belongs to: the small number printed under its line."""
    small = [ln for ln in p.lines((0, TOP, p.width / 2, FOOT)) if ln.size < 7.5 and ln.text.replace(" ", "").isdigit()]
    spots = []
    for ln in small:
        run: list[Glyph] = []
        for g in ln.glyphs + [None]:                                                  # type: ignore[list-item]
            if run and (g is None or g.x0 - run[-1].x1 > 3):
                spots.append((int("".join(x.c for x in run)), (run[0].x0 + run[-1].x1) / 2, run[0].base))
                run = []
            if g is not None:
                run.append(g)
    owner = {}
    for b in p.rules:
        near = [q for q, x, y in spots if b[0] - 6 <= x <= b[2] + 6 and 0 < y - b[1] < 11]
        if near:
            owner[b] = near[0]

    def look(g: Glyph) -> str:
        return next((f"u{q}" for b, q in owner.items() if b[0] - 1 <= (g.x0 + g.x1) / 2 <= b[2] + 1 and -1 < b[1] - g.base < 6), "")
    return look, set(owner.values())


def _key(pdf: Pdf) -> tuple[dict[str, dict[int, tuple[str, str]]], dict[str, dict[int, int]]]:
    keys: dict[str, dict[int, tuple[str, str]]] = {}
    scales: dict[str, dict[int, int]] = {}
    for n in range(len(pdf) - 1, 0, -1):
        p = pdf.page(n)
        head = " ".join(ln.text for ln in p.lines()[:3])
        sec = next((v[0] for v in TESTS.values() if re.search(rf"{'Mathematics' if v[0] == 'math' else v[1]} Scoring Key", head)), None)
        if not sec:
            continue
        keys[sec], scales[sec] = {}, {}
        for ln in p.lines((0, TOP, p.width / 2, p.height)):
            m = re.match(r"(\d{1,2}) ([A-DF-HJ])\b\s*(.*)", ln.text)
            if m:
                keys[sec][int(m[1])] = (m[2], re.sub(r"[^A-Z]", "", m[3]) if not re.search("Not", m[3]) else "-")
        for ln in p.lines((p.width / 2 + 5, TOP, p.width, p.height)):
            m = re.fullmatch(r"(\d+) (\d+)(?: (\d+) (\d+))?", ln.text)
            if m:
                scales[sec] |= {int(m[1]): int(m[2])} | ({int(m[3]): int(m[4])} if m[3] else {})
    return keys, scales


def _math_guess(text: str) -> str:
    """The key names no topic for a question that is only being tried out. For those, the words of the question decide."""
    if re.search(r"triang|circle|angle|area|perimeter|volume|radius|rectang|square (feet|inch|meter)|polygon|cube|cylinder|coordinate|parallel|diagonal", text, re.I):
        return "math.geometry"
    if re.search(r"probab|survey|sample|standard deviation|scatter", text, re.I):
        return "math.statistics"
    if re.search(r"average|median|mean\b|percent|ratio|fraction|integer|rate|how many|cost|\\\$|total", text, re.I):
        return "math.essential"
    return "math.functions" if re.search(r"function|f\(|log|sequence", text) else "math.algebra"


def _lines_named(r: _Reader, strips: list[Strip]) -> list[Line]:
    """The numbered lines of a reading passage. The margin numbers themselves are left out."""
    out = []
    for s in strips:
        for ln in r.lines(s):
            g, k = ln.glyphs, 0
            while k < len(g) and g[k].c.isdigit():
                k += 1
            number = int("".join(x.c for x in g[:k])) if k else 0
            if number and number % 5 == 0 and (k == len(g) or g[k].x0 - g[k - 1].x1 > 3) and g[0].x0 < s.x0 + 26:
                if k == len(g):
                    if out:
                        r.numbered[id(out[-1])] = number
                    continue
                ln = Line(g[k:], ln.page, ln.column)
                r.numbered[id(ln)] = number
            out.append(ln)
    return out


def parse(files: dict[str, bytes], source: str, name: str, url: str) -> Parsed:
    out = Parsed(source, "act", name)
    src = {"name": f"ACT, {name}", "url": url, "licence": "\u00a9 ACT Education Corp. For your own practice.", "origin": "official"}
    try:
        with opened(files["booklet"]) as pdf:
            _read(pdf, out, src)
    except NotPdf as e:
        raise Unreadable("That is not a PDF.") from e
    return out.finish(load_exam("act"))


def _read(pdf: Pdf, out: Parsed, src: dict[str, Any]) -> None:
    pages: dict[str, list[int]] = {}
    for n in range(len(pdf)):
        big = {g.c for g in pdf.page(n).glyphs if g.size > 30 and g.y0 < 80 and g.c in "1234"}
        if len(big) == 1:
            pages.setdefault(big.pop(), []).append(n)
    keys, scales = _key(pdf)
    if set(pages) != set(TESTS) or set(keys) != {v[0] for v in TESTS.values()}:
        raise Unreadable(f"Found {len(pages)} of 4 tests and {len(keys)} of 4 answer keys in that file.")
    r = _Reader(pdf, out)
    table: dict[str, Any] = {}
    for d, (sec, title, minutes, want) in TESTS.items():
        out.expected += want
        strips = [s for n in pages[d] for s in _strips(pdf.page(n), sec == "science")]
        if sec == "math":                                       # the right half is blank space for working
            strips = [Strip(s.page, 36, 334, s.y0, s.y1, 0) for s in strips if s.column == 0]
        marks = _scan(r, strips)
        first = next((i for i, m in enumerate(marks) if m[0] == ("q" if sec == "math" else "p")), 0)
        marks = marks[first:]
        ends = [m[2] for m in marks[1:]] + [None]
        qs: list[dict[str, Any]] = []
        pieces: list[tuple[str, list[Strip]]] = []              # passages, by numeral
        inside: dict[int, str] = {}                             # English: question -> passage
        for (what, label, at, skip), end in zip(marks, ends):
            part = _cut(strips, at, end)
            if sec == "english" and what != "p":
                part = part[:1]                                 # what follows in reading order is the next page's passage, not this question
            if what == "p":
                pieces.append((label, part))
            elif what == "q":
                qs.append({"n": int(label), "part": part, "skip": skip, "choices": [], "passage": len(pieces)})
            elif qs:
                qs[-1]["choices"].append((label, part, skip))
        qs.sort(key=lambda q: q["n"])
        met = {q["n"] for q in qs}
        bodies: list[dict[str, Any]] = []
        if sec == "english":
            bodies = _english(r, pdf, pages[d], inside)
        elif sec in ("reading", "science"):
            for label, part in pieces:
                bodies.append({"label": label, "lines": _lines_named(r, part) if sec == "reading" else [], "body": "", "part": part})
        for k, b in enumerate(bodies):
            if sec == "reading":
                shown = []
                for x in b["part"]:                             # some passages come with a graph or table
                    page = pdf.page(x.page)
                    for box in _merge([m for m in page.marks + page.rules if x.x0 < m[2] and m[0] < x.x1 and x.y0 < m[1] and m[3] < x.y1], 10):
                        if box[3] - box[1] > 30 and box[2] - box[0] > 60:
                            near = [ln for ln in b["lines"] if ln.page == x.page and ln.column == x.column and box[1] - 3 < ln.base < box[3] + 3]
                            b["lines"] = [ln for ln in b["lines"] if ln not in near]
                            shown.append(r.picture(Strip(x.page, x.x0, x.x1, box[1] - 3, box[3] + 3, x.column), " ".join(ln.text for ln in near)))
                b |= _reading(r, b["lines"])
                b["body"] = "\n\n".join([b["body"], *shown]).strip()
            elif sec == "science":
                body = r.flow(b["part"], passage=True)
                b["body"] = re.sub(r"^\*\*Passage [IVX]+\*\*\s*", "", body, flags=re.I)
            b["id"] = f"{out.id}-s{d}-p{k + 1}"
            out.passages.append({"id": b["id"], "exam": "act", "kind": "paired" if b.get("parts") else "prose", "title": b.get("title"), "body": b["body"], "parts": b.get("parts") or [], "source": src})
        ids = []
        for q in qs:
            qid = f"{out.id}-s{d}-q{q['n']:02d}"
            letter, cat = keys[sec].get(q["n"], ("", ""))
            here = bodies[(int(inside.get(q["n"], "0") or 0) if sec == "english" else q["passage"]) - 1] if bodies else None
            stem = r.flow(q["part"], q["skip"])
            choices = [{"id": a, "text": re.sub(r"^\*\*(.*)\*\*$", r"\1", r.flow(part, skip))} for a, part, skip in q["choices"]]
            want4 = "ABCD" if q["n"] % 2 else "FGHJ"
            if len(choices) != 4 and "".join(c["id"] for c in choices) in want4:        # pictures to choose from, printed side by side: show them all as printed
                whole = [x for x in [*q["part"], *(x for _, part, _ in q["choices"] for x in part)]]
                seen = {g.c for x in whole for ln in r.lines(x) for g in ln.glyphs if g.bold}
                if set(want4) <= seen:
                    stem = "\n\n".join([stem, *(y for y in (r.picture(x, f"Choices {', '.join(want4)}") for x in whole[len(q["part"]):]) if y)])
                    choices = [{"id": a, "text": f"Picture {a}"} for a in want4]
            if sec == "reading" and here:
                stem = _quote_lines(r, stem, here["lines"])
            kind = CATEGORY.get(cat) or {"math": _math_guess(stem), "english": "english.conventions", "reading": "reading.key_ideas"}.get(sec, "science.interpretation")
            if sec == "science" and here and cat not in CATEGORY:
                kind = "science.evaluation" if re.search(r"\*?(Student|Scientist|Hypothesis|Theory|Model|Theorist) [12]\b", here["body"]) and not re.search(r"(Experiment|Study|Trial) 1", here["body"]) \
                    else "science.interpretation"
            focus = f"q{q['n']}" if here and f"]{{#q{q['n']}}}" in here["body"] else None
            if [c["id"] for c in choices] != list(want4):
                out.dropped.append({"question": qid, "why": f"choices found: {', '.join(c['id'] for c in choices) or 'none'}"})
                continue
            out.items.append({
                "id": qid, "exam": "act", "section": sec, "type": kind, "difficulty": 2, "difficulty_basis": "guess", "response": {"kind": "one"}, "stem": stem or "Which choice is best?",
                "passage": here["id"] if here else None, "focus": focus, "choices": choices, "key": letter, "source": src | {"ref": f"{title} test, question {q['n']}"},
            } | publisher_key("ACT", letter or "no answer"))
            ids.append(qid)
        off = [f"{out.id}-s{d}-q{n:02d}" for n, (_, cat) in sorted(keys[sec].items()) if cat == "-"]
        for n in sorted(set(range(1, want + 1)) - met):
            out.dropped.append({"question": f"{out.id}-s{d}-q{n:02d}", "why": "not found in the file"})
        out.sections.append({"id": f"s{d}", "section": sec, "name": title, "minutes": minutes, "question_ids": ids})
        table[f"s{d}"] = {"of": want - len(off), "not_scored": off, "table": {str(k): v for k, v in sorted(scales[sec].items())}}
    out.scale = {"kind": "sections", "low": 1, "high": 36, "sections": table, "total": {"how": "mean", "of": ["s1", "s2", "s3"]}}


def _english(r: _Reader, pdf: Pdf, pages: list[int], inside: dict[int, str]) -> list[dict[str, Any]]:
    """The left column of every page is one running text, split at each PASSAGE heading."""
    bodies: list[dict[str, Any]] = []
    after = False                                               # past the last line of a passage, in the questions about all of it
    for n in pages:
        p = pdf.page(n)
        look, _ = _under(p)
        keep = [ln for ln in p.lines((36, TOP, p.width / 2 + 2, FOOT)) if not (ln.size < 7.5 and ln.text.replace(" ", "").isdigit())]
        for ln in keep:
            if re.fullmatch(r"PASSAGE [IVX]+", ln.text, re.I) and ln.glyphs[0].bold:
                bodies.append({"label": ln.text, "groups": [], "title": None, "looks": {}})
                after = False
                continue
            after |= bool(re.match(r"Questions? \d+|\d+\.\s", ln.text)) and (ln.glyphs[0].bold or ln.text.startswith("Q"))
            if after:
                if m := re.match(r"(?:Questions? )?(\d+)", ln.text):
                    inside.setdefault(int(m[1]), str(len(bodies)))
                continue
            if not bodies or FOOTER.match(ln.text):
                continue
            b = bodies[-1]
            if b["title"] is None and not b["groups"] and ln.glyphs[0].bold:
                b["title"] = ln.text
                continue
            for g in ln.glyphs:
                b["looks"][id(g)] = look(g)
                if m := re.match(r"u(\d+)", b["looks"][id(g)]):
                    inside.setdefault(int(m[1]), str(len(bodies)))
            if not b["groups"] or ln.x0 > 52:
                b["groups"].append([])
            b["groups"][-1].append(ln)
            for m in re.finditer(r"(?<![\w.,$])(\d{1,2})(?= |$)", ln.text):            # a boxed number marks a place, not words
                boxed = [g for g in ln.glyphs if g.bold and g.c.isdigit()]
                if boxed and int(m[1]) <= 50 and "".join(g.c for g in boxed) == m[1]:
                    inside.setdefault(int(m[1]), str(len(bodies)))
    for b in bodies:
        b["body"] = "\n\n".join(paragraphs(g, 100, lambda g_: b["looks"].get(id(g_), "")) for g in b["groups"])
    last = "1"
    for n in range(1, 51):
        last = inside.setdefault(n, last)
    return bodies


def _reading(r: _Reader, lines: list[Line]) -> dict[str, Any]:
    """Paragraphs start with an indent. The line or two about where the passage is from stands further left than the text."""
    usual = {c: Counter(round(ln.x0) for ln in lines if ln.column == c).most_common(1)[0][0] for c in {ln.column for ln in lines}}
    groups: list[list[Line]] = []
    was = ""
    for ln in lines:
        if re.match(r"PASSAGE [IVX]+$", ln.text, re.I):
            continue
        d = ln.x0 - usual[ln.column]
        now = "head" if re.match(r"Passage [AB]\b.{0,45}$", ln.text) and not re.search(r"[.,;]$| (is|and) ", ln.text) else "about" if d < -6 else "text"
        last = groups[-1][-1] if groups else None
        if last is None or now != was or now == "head" or now == "text" and d > 6 or ln.column == last.column and ln.page == last.page and ln.base - last.base > 24:
            groups.append([])
        groups[-1].append(ln)
        was = now
    heads = [i for i, g in enumerate(groups) if re.match(r"Passage [AB]\b.{0,45}$", g[0].text) and len(g) == 1]
    paras = [r.text(g, 100) for g in groups]
    if len(heads) == 2:
        a, b = heads
        return {"body": "\n\n".join(paras[:a]), "parts": [{"id": k, "label": groups[i][0].text, "body": "\n\n".join(x)} for k, i, x in (("a", a, paras[a + 1:b]), ("b", b, paras[b + 1:]))]}
    return {"body": "\n\n".join(paras)}


def _quote_lines(r: _Reader, stem: str, lines: list[Line]) -> str:
    """Our passages have no line numbers, so 'lines 58\u201373' also gets the words those lines start and end with."""
    marks = [(i, r.numbered[id(ln)]) for i, ln in enumerate(lines) if id(ln) in r.numbered]

    def words_at(n: int) -> str:
        i, k = min(marks, key=lambda m: abs(m[1] - n))
        j = i + n - k
        return lines[j].text if 0 <= j < len(lines) else ""

    def add(m: re.Match[str]) -> str:
        a, b = int(m[2]), int(m[3] or m[2])
        got = [words_at(n) for n in range(a, b + 1)] if marks and a <= b < a + 60 else []
        if not got or not all(got):
            return m[0]
        w = " ".join(got).replace("\u00ad ", "").split()
        said = " ".join(w) if len(w) <= 12 else f"{' '.join(w[:5])} \u2026 {' '.join(w[-5:])}"
        return f"{m[0]}, \u201c{safe(said)}\u201d"
    return re.sub(r"\b(lines?) (\d+)(?:\s?[\u2013-]\s?(\d+))?", add, stem)
