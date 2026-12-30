"""LSAC disclosure booklets: one real LSAT each, two columns, with the key and score table at the back.

Logic games left the test in 2024, so that section is skipped, and a booklet with games gives no scaled score.
"""
from __future__ import annotations

import re
from typing import Any

from smudge.exams import load_exam
from smudge.official.common import Parsed, Unreadable, paragraphs, publisher_key
from smudge.official.pdf import Line, NotPdf, Pdf, opened

LEADING = 11.3
KINDS = {"Logical Reasoning": "lr", "Reading Comprehension": "rc", "Analytical Reasoning": None}
# Question type from the words of the question. LSAC does not say. First match wins.
LR = (
    ("lr.parallel_flaw", r"(flaw|questionable|error).{0,90}(parallel|similar|resembles)|(parallel|similar).{0,60}(flaw|questionable)"),
    ("lr.parallel", r"pattern of reasoning|parallel|most (closely )?similar|similar to that|similar in its"),
    ("lr.most_strongly_supported", r"(logically|best) completes?|completes the (argument|passage|statement)"),
    ("lr.must_be_true", r"cannot\W+(also )?be true|which.{0,40}inferred if the .{0,40}(statements|claims).{0,20}true"),
    ("lr.principle", r"principle|proposition|generalization|conforms"),
    ("lr.role", r"\brole|figures in the|functions? in the argument|used in the argument"),
    ("lr.flaw", r"flaw|vulnerable to|questionable|\berrors?\b|misinterpret|overlooks|does not follow"),
    ("lr.method", r"proceeds|technique|strategy|by doing which|grounds on which|respon(d|ds|ding) to|does which one|by (pointing|offering)|method|argues? by|describes (how|the relation)"),
    ("lr.weaken", r"weaken|undermine|call.{0,12}into question|doubt|counter|criticism of|objection|challenge"),
    ("lr.evaluate", r"evaluat|useful to (know|determine|ask)|helpful to know|answer to which"),
    ("lr.resolve_paradox", r"resolve|reconcile|explain (the|why|how)|an? explanation (of|for)|paradox|discrepancy|account for|surprising"),
    ("lr.sufficient_assumption", r"if assumed|if which|(drawn|inferred|follows?) (logically )?(from its premises )?if|follows logically.{0,30} if|enables|allows the"),
    ("lr.necessary_assumption", r"assum\w+|depends|relies|presuppose"),
    ("lr.point_at_issue", r"disagree|agree (that|about|on|with)|at issue|committed to"),
    ("lr.must_be_true", r"must (also )?be (true|false)|cannot( also)? be true|could be true|be (rejected|inferred)|follows logically from"),
    ("lr.strengthen", r"strengthens?\b|adds? (the most )?support|if true.{0,40}(support|justif)|would.{0,12}if true"),
    ("lr.main_conclusion", r"main (conclusion|point)|overall conclusion|conclusion (drawn|of the)|expresses the conclusion|states the conclusion"),
    ("lr.most_strongly_supported", r"strongly support(ed|s? which)|most supports? which|provides? the most support for which|support (for )?which|strongly supported|suggests?|conclusion"),
    ("lr.strengthen", r"strengthen|support|justif|helps to"),
)
RC = (
    ("rc.comparative", r"both (of the )?passages|the two passages|authors of (both|the)( two)? passages|passage [AB]\b.{0,60}\bnot (in |to |the argument in )?passage [AB]\b|passage A and .{0,40}passage B|relationship between .{0,40}passage [AB]|in passage A.{0,120}in passage B|in passage B.{0,120}in passage A|author of passage A.{0,140}passage B|author of passage B.{0,140}passage A|from the passages"),
    ("rc.application", r"analogous|analogy|if true|if which one of the following were true|principles?\b|scenario|new (case|situation)|conform|\bmost (like|similar)\b|would most clearly (not )?fall|titles? for|educational programs|function most analogously|theory whose status"),
    ("rc.inference", r"(uses?|using) the (phrase|term|word)s?.{0,80}(to mean|refer)|message the author|to refer( primarily)? to|means? to refer|meaning of the (phrase|word|term)|(phrase|word|term).{0,90}(is used|as it is used|defines?)|defines"),
    ("rc.function_structure", r"^by describing|purpose (in|of the (reference|first|second|third|fourth|fifth|last|final|discussion|mention))|purpose of the author.s|function|organi[sz]|structure|(primarily|mainly) (in order )?to|in order to|serves|for the purpose|relat(ed|ion).{0,30}paragraph"),
    ("rc.main_point", r"main (point|idea|purpose)|primary (purpose|concern)|central (idea|topic)|best title|primarily concerned|summar"),
    ("rc.author_attitude", r"attitude|the author.{0,60}(agree|view|believes|considers?|regards?|holds|opinion|stance|tone|appear to value)"),
    ("rc.detail", r"according to|\bstates?\b|\bsays?\b|mention|identif|\bcites?\b|passage indicates|involves the claim|because$"),
    ("rc.inference", r"infer|suggests?|implie|most likely|support|statement"),
)


def kind_of(rules: tuple[tuple[str, str], ...], stem: str, default: str) -> str:
    return next((t for t, rx in rules if re.search(rx, stem, re.I)), default)


def _columns(pdf: Pdf, n: int) -> list[Line]:
    p = pdf.page(n)
    mid = p.width / 2
    out = []
    for c, (a, b) in enumerate(((0, mid), (mid, p.width))):
        out += [ln for ln in p.lines((a, 56, b, p.height - 20), c) if not re.search(r"GO ON TO THE NEXT|^S\s*T\s*O\s*P$|^-\s?\d+\s?-$|IF YOU FINISH|WORK ON ANY OTHER|WORK ON THIS SECTION|CHECK YOUR WORK|^YOU MAY|^TEST\.$", ln.text)]
    return out


def _sections(pdf: Pdf) -> list[tuple[str, int, list[Line]]]:
    """[(title, how many questions it says, lines)] in reading order."""
    out: list[tuple[str, int, list[Line]]] = []
    for n in range(len(pdf)):
        p = pdf.page(n)
        rows = p.lines()
        title = next((k for k in KINDS if any(k in ln.text for ln in rows[:4])), None)
        if not title or any(re.search(r"Answer Key|Conversion Table", ln.text) for ln in rows[:3]):
            continue
        lines = _columns(pdf, n)
        head = " ".join(ln.text for ln in p.lines((0, 40, p.width, p.height))[:6])
        m = re.search(r"Time\W*35\s*minutes\s*(\d+)\s*Questions", head)
        if m:
            start = next((ln.base for ln in p.lines((0, 40, p.width, p.height)) if ln.text.startswith("Directions")), 0)
            # The directions run across both columns until the first line that stays inside one.
            floor = start
            for ln in p.lines((0, start - 2, p.width, p.height)):
                cross = [g for g in ln.glyphs if p.width / 2 - 8 < (g.x0 + g.x1) / 2 < p.width / 2 + 8]
                if ln.base - floor < 16 and (cross or ln.base == start or ln.x1 < p.width / 2 + 200 and not re.match(r"\d+\.\s", ln.text)):
                    floor = ln.base
                else:
                    break
            lines = [ln for ln in lines if ln.base > floor + 2]
            out.append((title, int(m[1]), lines))
        elif out and out[-1][0] == title:
            out[-1][2].extend(lines)
    return out


def _questions(lines: list[Line], width: float, want: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(questions, passages). A question is its number, its lines and its lettered choices; a passage is what stands at the column's edge between them."""
    qs: list[dict[str, Any]] = []
    passages: list[dict[str, Any]] = []
    now: dict[str, Any] | None = None
    part: list[Line] | None = None
    edge = {0: 48.0, 1: 324.0}
    for ln in lines:
        inset = ln.x0 - edge[ln.column]
        m = re.match(r"(\d{1,2})\.\s+\S", ln.text)
        if m and int(m[1]) == len(qs) + 1 and inset < 10:
            cut = next(i for i, g in enumerate(ln.glyphs) if g.c == ".") + 1
            now = {"n": int(m[1]), "stem": [Line(ln.glyphs[cut:], ln.page, ln.column)], "choices": {}, "passage": len(passages)}
            qs.append(now)
            part = now["stem"]
            continue
        m = re.match(r"\(([A-E])\)\s*\S", ln.text)
        if now and m and m[1] == "ABCDE"[len(now["choices"])]:
            part = [Line(ln.glyphs[3:], ln.page, ln.column)]
            now["choices"][m[1]] = part
            continue
        # A choice's second line sits 54 points in. Passage text sits 26 in, 46 at the start of a paragraph.
        if (inset < 50 or re.fullmatch(r"Passage [AB]", ln.text)) and (now is None or len(now["choices"]) == 5) and not re.match(r"Questions \d+", ln.text):
            if now is not None or not passages:
                passages.append({"lines": []})
            now, part = None, passages[-1]["lines"]
        if part is not None:
            part.append(ln)
    return qs, passages


def _passage(lines: list[Line]) -> tuple[str, str, list[dict[str, str]]]:
    """(kind, body, parts)."""
    heads = [i for i, ln in enumerate(lines) if re.fullmatch(r"Passage [AB]", ln.text)]
    if len(heads) == 2:
        a, b = heads
        intro = paragraphs(lines[:a], LEADING)
        return "paired", intro, [{"id": k, "label": f"Passage {k.upper()}", "body": _indented(x)} for k, x in (("a", lines[a + 1:b]), ("b", lines[b + 1:]))]
    return "prose", _indented(lines), []


def _indented(lines: list[Line]) -> str:
    """Passages start a paragraph with an indent instead of a gap."""
    if not lines:
        return ""
    groups: list[list[Line]] = []
    left = min(ln.x0 - 276 * ln.column for ln in lines)
    for ln in lines:
        if not groups or ln.x0 - 276 * ln.column - left > 8:
            groups.append([])
        groups[-1].append(ln)
    return "\n\n".join(x for x in (paragraphs(g, LEADING) for g in groups) if x)


def _key(pdf: Pdf) -> list[dict[int, str]]:
    """One {question: letter} per section, in booklet order. The last rows have fewer letters, so each is placed by its position."""
    for n in range(len(pdf) - 1, 0, -1):
        rows = pdf.page(n).lines()
        if not any("Answer Key" in ln.text for ln in rows[:3]):
            continue
        spots: list[float] = []
        found = []
        for ln in rows:
            m = re.match(r"(\d{1,2})((?:\s+[A-E]){1,4})$", ln.text)
            if m:
                letters = [g for g in ln.glyphs if g.c in "ABCDE"]
                found.append((int(m[1]), letters))
                if len(letters) > len(spots):
                    spots = [(g.x0 + g.x1) / 2 for g in letters]
        out: list[dict[int, str]] = [{} for _ in spots]
        for q, letters in found:
            for g in letters:
                k = min(range(len(spots)), key=lambda i: abs(spots[i] - (g.x0 + g.x1) / 2))
                out[k][q] = g.c
        return out
    return []


def _scale(pdf: Pdf) -> dict[int, int]:
    for n in range(len(pdf) - 1, 0, -1):
        rows = pdf.page(n).lines()
        if any("Conversion Table" in ln.text for ln in rows[:3]):
            nums = [[int(x) for x in ln.text.split()] for ln in rows if re.fullmatch(r"\d+ \d+( \d+ \d+)?", ln.text)]
            return {r[i]: r[i + 1] for r in nums for i in range(0, len(r), 2)}
    return {}


def parse(files: dict[str, bytes], source: str, name: str, url: str) -> Parsed:
    out = Parsed(source, "lsat", name)
    src = {"name": f"LSAC, {name}", "url": url, "licence": "\u00a9 LSAC. For your own practice.", "origin": "official"}
    try:
        with opened(files["booklet"]) as pdf:
            sections, keys, scale = _sections(pdf), _key(pdf), _scale(pdf)
            width = pdf.page(0).width
    except NotPdf as e:
        raise Unreadable("That is not a PDF.") from e
    if len(sections) < 3 or len(keys) != len(sections):
        raise Unreadable(f"Found {len(sections)} sections and {len(keys)} answer columns in that file.")
    lr = 0
    for i, (title, want, lines) in enumerate(sections):
        sec = KINDS[title]
        if sec is None:
            out.skipped.append(f"{title} ({want} questions)")
            continue
        out.expected += want
        qs, passages = _questions(lines, width, want)
        ids, seen = [], {}
        for q in qs:
            qid = f"{source}-s{i + 1}-q{q['n']:02d}"
            answer = keys[i].get(q["n"])
            stem = paragraphs(q["stem"], LEADING)
            ask = stem.rsplit("\n\n", 1)[-1]
            pid = None
            if sec == "rc" and passages:
                pid = f"{source}-s{i + 1}-p{q['passage']}"
                if pid not in seen:
                    kind, body, parts = _passage(passages[q["passage"] - 1]["lines"])
                    out.passages.append({"id": pid, "exam": "lsat", "kind": kind, "title": None, "body": body, "parts": parts, "source": src})
                    seen[pid] = kind
            kind = kind_of(LR, ask, "lr.most_strongly_supported") if sec == "lr" else kind_of(RC, ask, "rc.detail")
            out.items.append({
                "id": qid, "exam": "lsat", "section": sec, "type": kind, "difficulty": 2, "difficulty_basis": "guess", "response": {"kind": "one"}, "stem": stem, "passage": pid,
                "choices": [{"id": k, "text": paragraphs(v, LEADING * 9)} for k, v in q["choices"].items()], "key": answer,
                "source": src | {"ref": f"Section {i + 1}, question {q['n']}"},
            } | publisher_key("LSAC", answer or "no answer"))
            if len(q["choices"]) != 5:
                out.items.pop()
                out.dropped.append({"question": qid, "why": f"{len(q['choices'])} of 5 choices found"})
                continue
            ids.append(qid)
        for n in range(len(qs) + 1, want + 1):
            out.dropped.append({"question": f"{source}-s{i + 1}-q{n:02d}", "why": "not found in the file"})
        lr += sec == "lr"
        out.sections.append({"id": f"s{i + 1}", "section": sec, "name": f"{title} {lr}" if sec == "lr" and sum(KINDS[t] == "lr" for t, _, _ in sections) > 1 else title, "minutes": 35, "question_ids": ids})
    if scale and not out.skipped:
        out.scale = {"kind": "total", "of": out.expected, "low": min(scale.values()), "high": max(scale.values()), "table": {str(k): v for k, v in sorted(scale.items())}}
    return out.finish(load_exam("lsat"))
