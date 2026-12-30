"""What every parser returns, and the small text helpers they share."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from smudge import items
from smudge.exams import ExamPack


class Unreadable(ValueError):
    """The file is not the test we expected. The message is for the student."""


@dataclass
class Parsed:
    """One whole test. `sections` rows are {id, section, name, minutes, question_ids}, in the order of the real test."""
    id: str
    exam: str
    name: str
    sections: list[dict[str, Any]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    passages: list[dict[str, Any]] = field(default_factory=list)
    images: dict[str, bytes] = field(default_factory=dict)
    scale: dict[str, Any] | None = None
    dropped: list[dict[str, str]] = field(default_factory=list)         # [{question, why}]
    skipped: list[str] = field(default_factory=list)                    # whole parts left out on purpose
    expected: int = 0                                                   # questions the file says it has, without skipped parts

    def finish(self, pack: ExamPack) -> "Parsed":
        """Keep only questions that pass the same check as our own bank. The rest are listed, never guessed at."""
        self._hyphens()
        by_id = {p["id"]: p for p in self.passages}
        good = []
        for it in self.items:
            bad = items.check_item(it, pack, by_id)
            if bad:
                self.dropped.append({"question": it["id"], "why": "; ".join(bad)[:300]})
            else:
                good.append(it)
        self.items = good
        kept = {it["id"] for it in good}
        for s in self.sections:
            s["question_ids"] = [q for q in s["question_ids"] if q in kept]
        used = {it.get("passage") for it in good}
        self.passages = [p for p in self.passages if p["id"] in used]
        text = repr(self.passages) + repr(self.items)
        self.images = {k: v for k, v in self.images.items() if f"/{k})" in text}
        return self


    def _hyphens(self) -> None:
        """'por-tion' was broken to fit the line, 'first-person' was not. The rest of the test says which: a broken word appears whole elsewhere, or its halves never do."""
        soft = "\u00ad"
        if soft not in repr_text(self.items) + repr_text(self.passages):
            return
        known = set(re.findall(r"[a-z]+(?:-[a-z]+)*", (repr_text(self.items) + repr_text(self.passages)).lower()))

        def fix(m: re.Match[str]) -> str:
            a, b = m[1], m[2]
            whole = (a + b).lower()
            both = len(a) > 2 and len(b) > 2 and a.lower() in known and b.lower() in known
            return a + b if whole in known or not (f"{a}-{b}".lower() in known or both) else f"{a}-{b}"

        def walk(v: Any) -> Any:
            if isinstance(v, str):
                return re.sub(r"([A-Za-z]+)\u00ad\s*([A-Za-z]+)", fix, v).replace(soft, "-")
            return [walk(x) for x in v] if isinstance(v, list) else {k: walk(x) for k, x in v.items()} if isinstance(v, dict) else v
        self.items, self.passages = walk(self.items), walk(self.passages)


def repr_text(v: Any) -> str:
    return v if isinstance(v, str) else " ".join(map(repr_text, v.values() if isinstance(v, dict) else v)) if isinstance(v, (dict, list)) else ""


def image_url(source: str, name: str) -> str:
    return f"/api/sources/{source}/files/{name}"


def safe(text: str) -> str:
    """Plain text as Markdown: nothing in it may start formatting or maths."""
    return re.sub(r"([\\$*_`~<])", r"\\\1", text)


def alt(text: str) -> str:
    return re.sub(r"[\[\]\\]|\s+", " ", text).strip()


def words(text: str) -> str:
    """For comparing two copies of the same words: no spacing, punctuation, case or marks."""
    return re.sub(r"[^a-z0-9.%=+<>-]", "", re.sub(r"\\[a-z]+|\*", "", text.lower().replace("\u2212", "-").replace("\u2013", "-"))).strip(".")


def publisher_key(name: str, answer: str, note: str = "") -> dict[str, Any]:
    """The two fields every official question shares. Publishers print a key, rarely a reason, and we do not make one up."""
    return {
        "explanation": {"key_step": f"{name} gives {answer}.", "full": note or f"{name} prints the answer without a reason. Ask the tutor to work it through with you."},
        "key_origin": {"method": "publisher", "detail": f"From {name}'s own answer key."},
    }


def paragraphs(lines: list[Any], leading: float, marks: Any = None) -> str:
    """Printed lines as Markdown paragraphs. A gap clearly larger than the usual line spacing starts a new one. Italics and bold are kept."""
    out: list[list[tuple[str, str]]] = []
    last = None
    for ln in lines:
        new = last is None or abs(ln.base - last.base) > leading * 1.18 and (ln.page, ln.column) == (last.page, last.column)
        if new:
            out.append([])
        elif out[-1]:
            prev = out[-1][-1]
            out[-1][-1] = (prev[0], prev[1] if prev[1].endswith("\u00ad") else prev[1] + ("" if re.search(r"\w[-\u2013\u2014/]$", prev[1]) else " "))
        out[-1] += pieces(ln.glyphs, marks)
        last = ln
    return "\n\n".join(x for x in (styled(p) for p in out) if x)


def pieces(glyphs: list[Any], marks: Any = None) -> list[tuple[str, str]]:
    """[(look, text)], where look is '', 'i', 'b' or 'bi', plus whatever `marks(glyph)` adds, such as an underline id."""
    out: list[tuple[str, str]] = []
    last = None
    for g in glyphs:
        look = ("b" if g.bold else "") + ("i" if g.italic else "") + (marks(g) if marks else "")
        space = " " if last is not None and (g.gap and g.x0 > last.x1 - 1 or g.x0 - last.x1 > 0.5 * max(g.size, last.size)) else ""
        if out and out[-1][0] == look:
            out[-1] = (look, out[-1][1] + space + g.c)
        else:
            if out:
                out[-1] = (out[-1][0], out[-1][1] + space)
            out.append((look, g.c))
        last = g
    return out


def styled(parts: list[tuple[str, str]]) -> str:
    """Join pieces into Markdown. An underline id 'u12' becomes [words]{#q12}, which a question's `focus` points to."""
    merged: list[tuple[str, str]] = []
    for look, text in parts:
        if merged and (merged[-1][0] == look or not text.strip()):
            merged[-1] = (merged[-1][0], merged[-1][1] + text)
        else:
            merged.append((look, text))
    out = ""
    for look, text in merged:
        core = text.strip()
        lead, trail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        if core and look[-1:] in "^_" and look:
            out += f"{lead}${look[-1]}{{{core.replace(chr(0x2212), '-')}}}${trail}"
            continue
        under = re.search(r"u(\d+)", look)
        plain = re.sub(r"u\d+", "", look)
        if not core:
            out += text
            continue
        t = safe(core)
        if plain and re.search(r"\w", core):
            mark = {"i": "*", "b": "**", "bi": "***"}[plain]
            t = f"{mark}{t}{mark}"
        if under:
            t = f"[{t}]{{#q{under[1]}}}"
        out += lead + t + trail
    return re.sub(r"[ \t]+", " ", out).strip()
