"""Right or wrong, read off a table. A mark means nothing by itself: a tick under "Correct" is a point and under "Got it wrong?" is a miss.
So every reading comes with whether it is beyond doubt. It is only when the heading is one of a few we know for certain and the cells leave no
second way to read them. Anything else, a heading nobody thought of included, is put to the student as a question before it is saved."""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Any, Iterable

SAYS = {"right": True, "correct": True, "correctly": True, "pass": True, "passed": True, "answered correctly": True, "got it right": True,
        "wrong": False, "incorrect": False, "incorrectly": False, "miss": False, "missed": False, "fail": False, "failed": False, "answered incorrectly": False, "got it wrong": False, "not correct": False}
MARKS = {**dict.fromkeys("✓✔☑✅√", ("tick", True)), **dict.fromkeys("✗✘✕✖×❌x", ("tick", False)), "yes": ("yes", True), "y": ("yes", True), "no": ("yes", False), "n": ("yes", False),
         "true": ("true", True), "t": ("true", True), "false": ("true", False), "f": ("true", False), "1": ("digit", True), "0": ("digit", False),
         "100%": ("share", True), "0%": ("share", False), "1/1": ("share", True), "0/1": ("share", False),
         "c": ("letter", True), "r": ("letter", True), "i": ("letter", False), "w": ("letter", False)}
BLANK = {"omitted", "omit", "skipped", "skip", "unanswered", "blank", "not answered", "no answer", "no response", "left blank", "did not answer", "not attempted", "unattempted", "not reached", "n/a", "none", "null", "-", "–", "—", "--"}
FILL = {"was", "is", "it", "i", "got", "get", "the", "my", "your", "you", "question", "q", "item", "final", "answered", "did", "or", "a", "y", "n", "yes", "no", "true", "false", "tf", "yn"}
AGAINST = re.compile(r"wrong|incorrect|miss|mistake|error|fail|notcorrect|notright")
KEYISH = re.compile(r"answer|choice|response|key|solution")


TRUTH = ({"true", "false", "t", "f", "not given"}, {"yes", "no", "y", "n", "not given"})


def answers(values: Iterable[Any]) -> int | None:
    """Which kind of true/false or yes/no answers a column holds, if it holds nothing else."""
    said = {tidy(v) for v in values if str(v or "").strip() and not blank(v)}
    return next((k for k, t in enumerate(TRUTH) if said and said <= t and said != {"not given"}), None)


def is_key(heading: str, values: Iterable[Any], given: Iterable[Any]) -> bool:
    """"Correct" beside "Your answer", both True and False: the right answer, not whether it was right. "Is correct" is still a mark."""
    k = answers(values)
    return k is not None and k == answers(given) and re.sub(r"[^a-z]", "", heading.lower()) in {"correct", "right"}


def tidy(v: Any) -> str:
    return re.sub(r"\s+", " ", str(v if v is not None else "").replace("\ufe0f", "")).strip().lower().rstrip("!. ")


def yes_no(v: Any) -> bool | None:
    """A plain word or mark on its own, for places where nothing can turn it round."""
    s = tidy(v)
    return SAYS[s] if s in SAYS else MARKS[s][1] if s in MARKS else None


def blank(v: Any) -> bool:
    return tidy(v) in BLANK or str(v or "").strip() in BLANK


def kind(heading: str) -> str:
    """What a heading says about its marks. "yes": a mark is a point. "plain": it only says there is a result. "status": the same, and a mark there could be about something else.
    "no": it seems to be about misses. "none": there is no heading. "other": it does not say. Only the first two can ever settle a mark."""
    if re.fullmatch(r"\s*|(Column|Words) \d+", heading or ""):
        return "none"
    split = [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", heading)]
    core, flat = tuple(w for w in split if w not in FILL), re.sub(r"[^a-z]", "", heading.lower())
    if core in {("correct",), ("correctly",), ("right",), ("correctness",)} or flat in {"iscorrect", "wascorrect", "isright", "gotitright", "answeredcorrectly"}:
        return "yes"
    if core in {("result",), ("results",), ("outcome",), ("score",), ("grade",), ("right", "wrong"), ("correct", "incorrect"), ("rw",), ("r", "w"), ("answer", "result"), ("mark", "on", "page")} or flat in {"rightwrong", "correctincorrect"}:
        return "plain"
    if core in {("status",), ("answer", "status"), ("points",), ("point",), ("mark",)}:
        return "status"
    return "no" if AGAINST.search(flat) or "not" in split else "other"


class Reading:
    """What each cell in one results column means, and which of those a person has to confirm. The empty cell is in here too, when the column only marks one side."""

    def __init__(self, heading: str, values: Iterable[Any], given: Iterable[Any] = (), empty: bool = True) -> None:
        cells = [str(v if v is not None else "").strip() for v in values]
        said = {v: tidy(v) for v in cells if v and not blank(v)}
        self.heading, self.kind = heading, kind(heading)
        self.means: dict[str, bool | None] = {}
        self.doubt: set[str] = set()
        used = set(said.values())
        letters = {s for s in used if len(s) == 1 and s.isalpha() and s.isascii()} - {"x"}
        fine = letters <= {"y", "n"} or letters <= {"t", "f"} or letters <= {"r", "w"} or letters <= {"c", "i"} and letters != {"c"} or letters == {"c"} and "x" in used
        numbers = {s for s in used if re.fullmatch(r"[\d.,/%\s-]+", s)}
        counts = numbers <= {"0", "1"} or numbers <= {"0%", "100%"} or numbers <= {"0/1", "1/1"}
        crossed = "✓✔☑✅√"
        ticks = {s for s in used if MARKS.get(s, ("",))[0] == "tick"}
        lone = bool(ticks) and not any(s in crossed for s in ticks) and not letters and not any(SAYS.get(s) for s in used)            # only crosses: is that a miss, or just the mark they use?
        for v, s in said.items():
            fam = MARKS.get(s, ("", None))[0]
            if s in SAYS:
                self.means[v] = SAYS[s]
            elif s not in MARKS or s in letters and not fine or s in numbers and not counts:
                self.means[v] = None
            elif fam == "tick" and lone:
                self.means[v] = self.kind == "yes"
            else:
                self.means[v] = MARKS[s][1] != (self.kind == "no")
        known = {b for b in self.means.values() if b is not None}
        both = len(known) == 2
        gaps = "" in cells
        if gaps and empty and len(known) == 1 and self.kind in ("yes", "no"):
            self.means[""] = not known.copy().pop()
            self.doubt.add("")
        given = list(given)
        truth = answers(given) is not None
        options = {tidy(g) for g in given if str(g or "").strip()}
        for v, s in said.items():
            fam = MARKS.get(s, ("", None))[0]
            if self.means[v] is None:
                continue
            if s in SAYS:
                sure = self.kind in ("yes", "plain") or self.kind in ("status", "none") and both          # a word that never changes may be a label
            elif self.kind == "yes":
                sure = not (truth and fam in ("true", "yes")) and (both or not gaps and not (fam == "tick" and lone)) and not (fam == "digit" and options and all(re.fullmatch(r"[\d.,/−-]+", o) for o in options))        # 1 and 0 could be the answers themselves
            elif self.kind == "plain":
                sure = both and (fam in ("tick", "letter", "share") or fam == "digit" and bool(re.search("score|grade", heading, re.I)))
            else:
                sure = False
            if not sure:
                self.doubt.add(v)
        if "" in self.doubt:
            self.doubt |= {v for v, b in self.means.items() if b is not None}

    def share(self, values: Iterable[Any]) -> float:
        """How much of the column this reads."""
        cells = [v for v in (str(v or "").strip() for v in values) if v and not blank(v)]
        return sum(self.means.get(v) is not None for v in cells) / len(cells) if cells else 0


def column(columns: list[str], rows: list[dict[str, str]], first: tuple[str, ...], answers: bool) -> str | None:
    """The column that says right or wrong, or none. One whose heading says nothing about it, such as "Guessed", is never taken for its ticks: the student can still pick it."""
    best: list[tuple[tuple[int, float], str]] = []
    for k, c in enumerate(columns):
        vals = [r[c] for r in rows]
        r = Reading(c, vals)
        part, n = r.share(vals), re.sub(r"[^a-z0-9]", "", c.lower())
        if not part or r.kind in ("none", "other") and KEYISH.search(n):
            continue
        worded = any(tidy(v) in SAYS for v in vals)
        both = len({b for b in r.means.values() if b is not None}) == 2
        if r.kind in ("yes", "plain", "status"):
            rank = 0 if part >= .5 else 5
        elif part < .8:
            continue
        elif r.kind == "no":
            rank = 1
        elif r.kind == "none":
            if not worded and not both or not worded and all(len(tidy(v)) == 1 and tidy(v).isalnum() for v in vals if str(v).strip()):
                continue
            rank = 2
        elif any(w in n for w in ("result", "outcome", "correct", "right")):
            rank = 3
        elif worded and not answers:
            rank = 4
        else:
            continue
        best.append(((rank, first.index(n) if n in first else 50 + k), c))
    return min(best)[1] if best else None


def marked(values: Iterable[Any], pro: bool) -> dict[str, bool] | None:
    """For a column that is one half of a "Right" and "Wrong" pair: which cells carry its mark. None when it holds anything else."""
    said = {str(v or "").strip() for v in values} - {""}
    used = {tidy(v) for v in said}
    if not said or not all(s in MARKS or s in SAYS or s in BLANK for s in used) or not used - BLANK:
        return None
    mixed = any(s in "✓✔☑✅√" for s in used)
    return {v: False if s in BLANK else SAYS[s] == pro if s in SAYS else MARKS[s][1] or MARKS[s][0] == "tick" and not mixed or s == ("r" if pro else "w") for v in said for s in [tidy(v)]}


def pair(columns: list[str], rows: list[dict[str, str]], correct: str | None) -> tuple[str, str] | None:
    """("Right", "Wrong") when each has a column of its own."""
    pros = [c for c in ([correct] if correct else []) + columns if kind(c) == "yes" and marked([r[c] for r in rows], True)]
    cons = [c for c in columns if kind(c) == "no" and marked([r[c] for r in rows], False)]
    return (pros[0], cons[0]) if pros and cons else None


def pair_sure(pro: str, con: str) -> bool:
    plain = lambda h: re.sub(r"[^a-z]", "", h.lower())  # noqa: E731
    return plain(pro) in ("right", "correct") and plain(con) in ("wrong", "incorrect", "missed", "miss")


# ---- when only the two answers are there ----
def number(s: str) -> tuple[Fraction, bool, bool] | None:
    """(value, written as a percent, written as a fraction). "−5", "-5.0", "1,200", "$4", "3/4", "1 1/2", ".75", "75%"."""
    s = re.sub(r"^([+-]?)\s*[$£€]\s*", r"\1", s.strip().replace("−", "-").replace("–", "-").replace("⁄", "/"))
    share, s = s.endswith("%"), s.rstrip("%").strip()
    if re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    try:
        if m := re.fullmatch(r"([+-]?)(\d{1,9})\s+(\d{1,9})\s*/\s*(\d{1,9})", s):
            v = int(m[2]) + Fraction(int(m[3]), int(m[4]))
            v = -v if m[1] == "-" else v
        elif m := re.fullmatch(r"([+-]?\d{1,9}(?:\.\d{1,9})?)\s*/\s*([+-]?\d{1,9}(?:\.\d{1,9})?)", s):
            v = Fraction(m[1]) / Fraction(m[2])
        elif re.fullmatch(r"[+-]?(\d{1,15}(\.\d{0,15})?|\.\d{1,15})", s):
            v = Fraction(s if s[-1] != "." else s[:-1])
        else:
            return None
    except ZeroDivisionError:
        return None
    return v / 100 if share else v, share, "/" in s


def same(given: str, key: str) -> bool | None:
    """Is this answer the key? By value, never by which digits it has. None when that cannot be told: two ways of writing something may still be one answer."""
    a, b = re.sub(r"\s+", " ", given.replace("−", "-")).strip().casefold(), re.sub(r"\s+", " ", key.replace("−", "-")).strip().casefold()
    if a == b:
        return True
    x, y = number(given), number(key)
    if x and y:
        if x[0] == y[0]:
            return True
        if x[1] != y[1] and x[0] * (1 if x[1] else Fraction(1, 100)) == y[0] * (1 if y[1] else Fraction(1, 100)):
            return None                                         # 75 and 75%
        if x[2] != y[2]:                                        # .333 for 1/3: some tests take it
            dec = a if y[2] else b
            places = len(dec.rstrip("%").partition(".")[2])
            if places >= 2 and abs(x[0] - y[0]) < Fraction(1, 10 ** places):
                return None
        return False
    many = [p for p in re.split(r"\s*(?:;|\bor\b|,\s+)\s*", key) if p]
    if x and len(many) > 1 and all(number(p) for p in many):    # a key that takes more than one
        each = [same(given, p) for p in many]
        return True if True in each else None if None in each else False
    picks = lambda s: frozenset(re.findall(r"[a-j]", s)) if re.fullmatch(r"\(?[a-j]\)?([\s,;&+]*(and )?\(?[a-j]\)?)*\.?", s) and (len(s) < 3 or re.search(r"[\s,;&+(). ]", s) or s.upper() in (given.strip(), key.strip())) else None  # noqa: E731
    p, q = picks(a), picks(b)
    if p and q:
        return p == q
    if any(a in few and b in few for few in TRUTH):
        return a[0] == b[0] and len(b) != len("not given") != len(a)            # T is TRUE. N is not NOT GIVEN
    return None
