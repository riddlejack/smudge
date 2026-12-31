"""Bringing a record in. Reads almost any table of answers, guesses which column is which, says what is unclear, and keeps the good rows."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import secrets
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from smudge import incoming, verdict
from smudge.api.http import ApiError
from smudge.contract import iso_utc
from smudge.exams import built_in
from smudge.record import Record

# our field -> what other files call it, best first
CALLED: dict[str, tuple[str, ...]] = {
    "correct": ("correct", "result", "iscorrect", "outcome", "rightwrong", "right", "status", "score", "grade", "correctness"),
    "type": ("qtype", "questiontype", "type", "topic", "category", "skill", "subtopic", "subject", "area", "domain", "tag", "tags", "section"),
    "given": ("given", "youranswer", "myanswer", "answered", "selected", "yourpick", "response", "chosen", "studentanswer", "pick", "choice", "answer"),
    "key": ("answerkey", "key", "correctanswer", "rightanswer", "creditedresponse", "creditedanswer", "correctresponse", "credited", "solution"),
    "at": ("answeredat", "date", "datetime", "timestamp", "time", "completed", "completedat", "day", "attempted", "submitted", "finished", "when"),
    "seconds": ("seconds", "timespent", "timetaken", "duration", "secs", "timesec", "timeseconds", "timems", "times", "timemin", "timemins", "timem", "pace", "minutes", "mins", "milliseconds", "time"),
    "difficulty": ("difficulty", "level", "diff", "stars"),
    "timed": ("clock", "timed", "timing", "mode"),
    "id": ("questionid", "id", "question", "qid", "number", "questionnumber", "questionno", "qnumber", "qnum", "qno", "q", "no"),
    "url": ("sourceurl", "url", "link"),
    "note": ("note", "notes", "comment", "comments", "why", "reason"),
    "set": ("sessionid", "set", "session", "preptest", "practicetest", "test", "testname", "exam", "quiz", "problemset", "platformtestid", "tab"),
    "section": ("sectionnumber", "sectionno", "section", "sec", "sect", "module", "part"),
}
HARD = {"easy": 1, "e": 1, "low": 1, "medium": 2, "med": 2, "m": 2, "moderate": 2, "hard": 3, "h": 3, "high": 3, "hardest": 4, "very hard": 4, "very easy": 1}
FORMS = ("%m/%d/%Y", "%m/%d/%y", "%d/%m/%Y", "%d/%m/%y", "%Y/%m/%d", "%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y", "%Y-%m-%d")
CLOCKS = ("", " %H:%M", " %H:%M:%S", " %I:%M %p", " %I:%M:%S %p", " %I:%M%p")
WHY = {"type": "Not a question type we know.", "correct": "Not right or wrong.", "at": "Not a date we can read."}
NONE = {"type": "No topic in this row.", "correct": "No result in this row.", "at": "No date in this row."}
LEFT = {"blank": "Left blank, so not counted.", "sums": "A line of totals, not an answer.", "you": "You left this one out.", "compare": "The two answers could not be compared.", "clash": "The answers and the result do not agree.",
        "both": "Marked as right and as wrong."}
EXAMS = {"gre", "gmat", "lsat", "sat", "act", "mcat", "toefl", "ielts", "cfa", "usmle", "dat", "oat", "pcat"}
LOOKS_LIKE = 5                                  # this many answers alike, in a list with no dates and no name, and we ask if it is the same list
CLOSE = .4                                      # how much of a name must match before nobody is asked
TOTALS = re.compile(r"(grand )?(totals?|averages?|sum|overall|summary)\b.*", re.I)


def norm(s: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def table(text: str) -> incoming.Table:
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = [x for x in text.split("\n") if x.strip(" ,;\t")]
    if len(lines) < 2:
        raise ApiError(400, "There are no rows in that file.", "It needs a line of column names, then one line per answer.")
    sep = max("\t;,|", key=lambda c: (sum(c in x for x in lines[:12]), sum(x.count(c) for x in lines[:12])))
    try:
        return grid(cells(text, sep))
    except csv.Error:
        raise ApiError(400, "That file could not be read as a table.", "Save it again as CSV, with one line per answer.") from None


def cells(text: str, sep: str) -> list[list[str]]:
    """The rows of a CSV. A quote mark that is never closed would swallow the rows after it, so then every line is read by itself."""
    rows = list(csv.reader(io.StringIO(text), delimiter=sep))
    usual = Counter(len(r) for r in rows).most_common(1)[0][0] - 1
    if any(x.count(sep) >= max(1, usual) for r in rows for c in r if "\n" in c for x in c.split("\n")[1:]):
        rows = [[c.strip(' "') for c in x.split(sep)] if x.count('"') % 2 else next(csv.reader([x], delimiter=sep), []) for x in text.split("\n")]
    return [[c.strip() for c in r] for r in rows if any(c.strip() for c in r)]


def grid(rows: list[list[str]]) -> incoming.Table:
    """Headings and rows out of plain cells. A list that has no headings keeps its first row, and anything that is not carried on is counted."""
    if not rows:
        raise ApiError(400, "There are no rows in that file.", "It needs a line of column names, then one line per answer.")
    known = {n for names in CALLED.values() for n in names}
    called = lambda c: norm(c) in known or c.strip() in ("#", "№") or verdict.kind(c) in ("yes", "plain", "status", "no") and verdict.tidy(c) not in verdict.SAYS  # noqa: E731
    seen = [Counter(verdict.tidy(r[j]) for r in rows if len(r) > j) for j in range(max(map(len, rows)))]
    says = [sum(n for w, n in c.items() if w in verdict.SAYS) for c in seen]

    def data(i: int, j: int) -> bool:
        """This cell is one of its column's values, not the column's name."""
        c = verdict.tidy(rows[i][j])
        return bool(c) and (bool(re.match(r"[\d✓✔✗✘]", c)) or seen[j][c] > sum(r == rows[i] for r in rows) or c in verdict.SAYS and says[j] > seen[j][c])
    best: tuple[int, int] | None = None
    for i in range(min(8, len(rows))):
        given = [j for j, c in enumerate(rows[i]) if c]
        values = sum(data(i, j) for j in given)
        names = sum(called(rows[i][j]) and not data(i, j) for j in given)
        if names and names >= values and (best is None or names - values > best[0]):
            best = (names - values, i)
    lost: Counter[str] = Counter()
    top = best[1] if best else None
    if top is None and not any(data(0, j) for j in range(len(rows[0]))) and len(rows) > 1:
        top = 0                                                 # names we do not know, but nothing in them looks like a result
    head = rows[top] if top is not None else []
    if top:
        lost["Above the headings."] = sum(sum(map(bool, r)) > 1 for r in rows[:top])
    body = [r for r in rows[top + 1 if top is not None else 0:] if r != head]
    if again := len(rows) - (top + 1 if top is not None else 0) - len(body):
        lost["The headings, a second time."] = again
    full = lambda r: max((k + 1 for k, c in enumerate(r) if c), default=0)  # noqa: E731
    wide = max(len(head), 0 if not body else sorted(full(r) for r in body)[len(body) // 2])
    names_: list[str] = []
    for k in range(wide):
        c = (head[k] if k < len(head) else "") or f"Column {k + 1}"
        names_.append(c if c not in names_ else f"{c} ({k + 1})")
    good = [r for r in body if full(r) <= wide]
    if len(good) < len(body):
        lost["More cells than there are headings, so its columns do not line up."] = len(body) - len(good)
    return incoming.Table(names_, [dict(zip(names_, r + [""] * wide)) for r in good], lost)


def spaced(s: Any) -> str:
    """'Craft & Structure', 'Craft and Structure' -> 'craft structure'."""
    return " ".join(w for w in re.findall(r"[a-z0-9]+", str(s or "").lower()) if w != "and")


def fits(rec: Record, word: str, hint: str = "") -> list[tuple[float, str]]:
    """'Flaw', 'LR - Flaw', 'lr.flaw', 'Algebra: Inequalities' -> [(how well, type or subtype id)], best first. A section named in the word, or in the row's own section column, decides."""
    if "." in word and rec.names(word):
        return [(1.0, word)]
    whole = spaced(word)
    marks = {s["id"]: {norm(s["id"]), norm(s["short"]), norm(s["name"])} for s in rec.pack.sections}
    named = {s for s, m in marks.items() if norm(hint) in m}
    parts = [x for x in re.split(r"\s*[-–—:|/()\[\]]\s*|\s+", word) if x]
    for s, m in marks.items():
        if any(norm(x) in m for x in parts) and any(norm(x) not in m for x in parts):
            named.add(s)
            word = " ".join(x for x in parts if norm(x) not in m)
    w, also, out = spaced(word), {t["id"]: {spaced(x) for x in t.get("also") or []} for t in rec.pack.types}, []
    inside = lambda a, b: re.search(r"\b" + re.escape(a), b)  # noqa: E731       # from the start of a word: "ratio" is not in "separation"
    if not w:
        return []
    for scope, name in rec.names.all.items():
        if "." not in scope or len(named) == 1 and rec.names.section[scope] not in named:
            continue
        best = 1.0 if {w, whole} & also.get(scope, set()) else 0.0
        for n in {spaced(name), spaced(name.partition("(")[0]), spaced(scope.rpartition(".")[2].replace("_", " ")) if scope in rec.pack.type_by_id else ""} - {""}:         # a sub-topic's id is our own shorthand, not a name a site would use
            best = max(best, 1.0 if n == w else .8 * len(n) / len(w) if len(n) > 3 and inside(n, w) else .7 * len(w) / len(n) if len(w) > 3 and inside(w, n) else 0)
        if best > .25:
            out.append((best, scope))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def guess_type(rec: Record, word: str, hint: str = "") -> tuple[str | None, bool]:
    """(what a topic word means here, sure). What the person matched by hand before comes first. Not sure when a topic in another section is called that too."""
    if (known := _taught(rec).get(norm(word))) and agrees(rec, known, hint):
        return known, True
    got = fits(rec, word, hint)
    whole = next(((fit, sc) for fit, sc in got if sc in rec.pack.type_by_id), None)
    if whole and whole[0] >= CLOSE:                             # a topic's own name comes before a sub-topic of some other topic, unless the word is exactly that sub-topic's name
        got = [(fit, sc) for fit, sc in got if sc in rec.pack.type_by_id or whole[0] < 1 and (fit == 1 or sc.startswith(whole[1] + "."))]
    if not got:
        return None, True
    top, scope = got[0]
    said, called = set(spaced(word).split()), set(spaced(rec.names(scope)).split())
    if (said - called) & {"not", "cannot", "false", "except"} and norm(word) != norm(scope.rpartition(".")[2]):
        return scope, False                                     # "Cannot be true" is not "Must be true", whatever a list of other names says
    if top < CLOSE or top < 1 and not whole and scope not in rec.pack.type_by_id:
        return scope, False                                     # only a little like it: worth offering, not worth trusting
    plain = lambda sc: norm(word) in norm(rec.names(sc)) or norm(word) in {norm(x) for x in (rec.pack.type_by_id.get(sc) or {}).get("also") or []}  # noqa: E731
    kind = lambda sc: ".".join(sc.split(".")[:2])  # noqa: E731
    if any(fit >= top and kind(sc) != kind(scope) for fit, sc in got[1:]):
        return scope, False                                     # two topics fit it equally well
    return scope, not any(rec.names.section[sc] != rec.names.section[scope] and (fit >= top or plain(sc)) for fit, sc in got[1:])


def agrees(rec: Record, scope: str, hint: str) -> bool:
    """False when the row names its section and this topic is in another one."""
    named = {s["id"] for s in rec.pack.sections if norm(hint) and norm(hint) in {norm(s["id"]), norm(s["short"]), norm(s["name"])}}
    return not named or rec.names.section.get(scope) in named


def _taught(rec: Record) -> dict[str, str]:
    r = rec.con.execute("SELECT value_json FROM settings WHERE key = ?", (f"import_words:{rec.pack.id}",)).fetchone()
    return {w: t for w, t in json.loads(r[0]).items() if rec.names(t)} if r else {}


def place(name: Any) -> str:
    """A test's name, however it is written: "PT 140", "PrepTest 140", "LSAT PrepTest 140"."""
    return re.sub(r"^(?:lsat)?(?:preptest|practicetest|pt)(?=[a-z]?\d)", "preptest", norm(name))


def pinned(ref: Any, set_: Any) -> bool:
    """These name one question and no other. A bare "12" does not: every quiz has one."""
    return bool(norm(ref)) and bool(norm(set_) or not re.fullmatch(r"(\d{1,2}-)?\d{1,3}", str(ref).strip()))


def _teach(rec: Record, values: dict[str, str]) -> None:
    """Remember the matches made by hand, so next week's export does not ask again."""
    new = {norm(w): t for w, t in values.items() if norm(w) and rec.names(t) and guess_type(rec, w) != (t, True)}
    if new:
        rec.con.execute("INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json", (f"import_words:{rec.pack.id}", json.dumps(_taught(rec) | new)))


def guess(rec: Record, columns: list[str], rows: list[dict[str, str]]) -> dict[str, Any]:
    cols: dict[str, str] = {}
    name = lambda c: norm(c) or ("number" if c.strip() in ("#", "№") else "")  # noqa: E731
    keyed = any(name(c) in CALLED["key"] for c in columns) and any(name(c) in CALLED["given"] for c in columns)
    if c := verdict.column(columns, rows, CALLED["correct"], keyed):
        cols["correct"] = c
    for field, names in CALLED.items():
        near = [(n, c) for n in names for c in columns if len(n) > 4 and n in name(c)]
        for n, c in [(n, c) for n in names for c in columns if name(c) == n] + near if field != "correct" else ():      # a heading that is exactly a name we know, before one that only has it inside
            if c not in cols.values() and not (field == "set" and rows and all(other_exam("", r[c]) for r in rows if r[c])):
                cols[field] = c
                break
    if "key" not in cols and {"given", "correct"} <= set(cols) and verdict.is_key(cols["correct"], [r[cols["correct"]] for r in rows], [r[cols["given"]] for r in rows]):
        cols["key"] = cols.pop("correct")
        rest = [c for c in columns if c not in cols.values()]
        if (c := verdict.column(rest, rows, CALLED["correct"], True)) and verdict.kind(c) in ("yes", "plain", "status"):       # a result of its own settles what "Correct" is
            cols["correct"] = c
    if "key" not in cols and "given" in cols:                   # "Your answer" beside "Correct", with an answer under it and not a mark
        cols |= {"key": c for c in columns if c not in cols.values() and verdict.kind(c) == "yes" and any(r[c] for r in rows) and not verdict.Reading(c, [r[c] for r in rows]).share([r[c] for r in rows])}
    if both := verdict.pair(columns, rows, cols.get("correct")):
        cols = {f: c for f, c in cols.items() if c not in both} | {"correct": both[0], "wrong": both[1]}
    if "at" in cols and "seconds" not in cols and all(re.fullmatch(r"[\d:.\s]*[smh\s\d]*", r[cols["at"]]) and "/" not in r[cols["at"]] for r in rows[:20]) and norm(cols["at"]) == "time":
        cols["seconds"] = cols.pop("at")
    looks: dict[str, Callable[[str], Any]] = {"at": lambda v: when(v, timezone.utc, False) or when(v, timezone.utc, True), "type": lambda v: guess_type(rec, v)[0]}
    for field, fits in looks.items():                       # no heading we know: go by what is in the column
        if field not in cols:
            for c in columns:
                some = [r[c] for r in rows[:40] if r[c].strip()]
                if c not in cols.values() and some and sum(bool(fits(v)) for v in some) >= .8 * len(some) and not (field == "at" and all(v.strip().isdigit() for v in some)):
                    cols[field] = c
                    break
    bare = [c for c in columns if verdict.kind(c) == "none" and c not in cols.values()]
    if "id" not in cols and (c := next((c for c in bare if len({r[c] for r in rows}) == len(rows) > 2 and all(re.fullmatch(r"\d{1,3}", r[c]) for r in rows)), None)):
        cols["id"] = c
    if "seconds" not in cols and (c := next((c for c in bare if c != cols.get("id") and any(r[c] for r in rows) and all(re.fullmatch(r"(\d{1,2}:)?\d{1,2}:\d\d|(\d+ ?m\w* ?)?\d+ ?s\w*", r[c]) for r in rows if r[c])), None)):
        cols["seconds"] = c
    values: dict[str, dict[str, str]] = {}
    if "type" in cols:
        values["type"] = {v: g[0] for v in dict.fromkeys(one_spelling([r[cols["type"]].strip() for r in rows]).values()) if (g := guess_type(rec, v))[0] and g[1]}
    return {"columns": cols, "values": values, "day_first": bool((order := day_order(rec, rows, cols.get("at"))) and order["guess"] == "day")}


def day_order(rec: Record, rows: list[dict[str, str]], col: str | None) -> dict[str, Any] | None:
    """Whether 01/12/2026 is in January or December. `sure` when a date in the file settles it: one that only fits one way, or one way that puts answers in the future. None: no date here can be read two ways."""
    if not col:
        return None
    seen = [m for r in rows if (m := re.match(r"\s*(\d{1,2})([/.-])(\d{1,2})[/.-](\d{4}|\d\d)(?!\d)", str(r.get(col) or "")))]
    two = [m for m in seen if int(m[1]) <= 12 and int(m[3]) <= 12 and m[1].zfill(2) != m[3].zfill(2)]
    if not two:
        return {"guess": "day", "sure": True} if any(int(m[1]) > 12 >= int(m[3]) for m in seen) else None
    votes = Counter("day" if int(m[1]) > 12 else "month" for m in seen if (int(m[1]) > 12) != (int(m[3]) > 12))
    text, late = [m[0].strip() for m in two], rec.now + timedelta(days=1)
    ahead = {k: any((d := when(t, rec.tz, k == "day")) and d > late for t in text) for k in ("day", "month")}
    if len(votes) == 1 or not votes and ahead["day"] != ahead["month"]:
        return {"guess": next(iter(votes)) if votes else "month" if ahead["day"] else "day", "sure": True}
    out = {k: when(text[0], rec.tz, k == "day") for k in ("day", "month")}
    return {"guess": votes.most_common(1)[0][0] if votes else "day" if two[0][2] == "." else "month", "sure": False, "example": text[0]} | {k: v and rec.day(iso_utc(v)).isoformat() for k, v in out.items()}


def other_exam(mine: str, text: Any) -> str | None:
    """The exam a cell names, when it is not the one this record is for: "GMAT", "SAT Practice Test 4"."""
    w = re.match(r"\s*([A-Za-z]+)\b", str(text or ""))
    name = w[1].lower() if w else ""
    own = mine.split("-")[0]
    return name.upper() if name in EXAMS | built_in() and name != own else None


def other_site(mine: str, url: Any) -> str | None:
    """The same, from an address such as gmat.example.com. "act" and "sat" are ordinary words, so only a whole part of the address counts."""
    m = re.match(r"https?://([^/?#]+)", str(url or ""), re.I)
    parts = {x for p in m[1].lower().split(".") for x in (p, *p.split("-"))} if m else set()
    hit = parts & (EXAMS | built_in())
    return None if mine.split("-")[0] in hit else next((x.upper() for x in sorted(hit)), None)


def one_spelling(words: list[str]) -> dict[str, str]:
    """'Flaw', 'FLAW', 'flaw ' -> the first way the file writes it."""
    first: dict[str, str] = {}
    return {w: first.setdefault(norm(w) or w, w) for w in words if w}


def yes_no(v: Any) -> bool | None:
    return verdict.yes_no(v)


class Results:
    """What each row's result is, and whether that is beyond doubt. `ask` holds the reading back until the student has said it is right, or has turned it round."""

    def __init__(self, rows: list[dict[str, str]], m: dict[str, Any], doubted: bool = False, looked: bool = False) -> None:
        cols, said = m.get("columns") or {}, m.get("result") or {}
        self.col, self.con, self.picks = cols.get("correct") or "", cols.get("wrong") or "", (m.get("values") or {}).get("correct") or {}
        self.given, self.key = cols.get("given") or "", cols.get("key") or ""
        plain = [r for r in rows if not totals_line(r, self.col)]
        self.paired = bool(self.con and self.con != self.col and self.col)
        self.pro = verdict.marked([r.get(self.col) for r in rows], True) or {} if self.paired else {}
        self.anti = verdict.marked([r.get(self.con) for r in rows], False) or {} if self.paired else {}
        self.read = verdict.Reading(self.col, [r.get(self.col) for r in plain], [r.get(self.given) for r in plain], empty=not looked)
        self.means = self.read.means | {v: self.read.means.get(t) for r in rows if (v := str(r.get(self.col) or "").strip()) and v not in self.read.means for t in self.read.means if verdict.tidy(t) == verdict.tidy(v)}
        self.some = any(v and not verdict.blank(v) for v in (str(r.get(self.given) or "").strip() for r in plain))
        self.name = f"{self.col} / {self.con}" if self.paired else self.col
        settled = said.get("column") == self.name or (m.get("correct_is") or {}).get("as") == "mark" and m["correct_is"].get("column") == self.name
        self.flip = settled and said.get("flip") is True
        doubt = self.paired and not verdict.pair_sure(self.col, self.con) or doubted and not self.col or not self.paired and any(v not in self.picks for v in self.read.doubt)
        self.doubt, self.ask = bool(doubt), bool(doubt) and not settled
        if self.doubt and not self.paired and self.col:           # the answers beside it can show which way round it is. Still asked, but asked the likely way
            told = [(b, verdict.same(str(r.get(self.given) or ""), str(r.get(self.key) or ""))) for r in plain if (b := self.means.get(str(r.get(self.col) or "").strip())) is not None and r.get(self.given) and r.get(self.key)]
            if sum(b != e for b, e in told if e is not None) > sum(b == e for b, e in told if e is not None):
                self.means = {v: None if b is None else not b if v in self.read.doubt else b for v, b in self.means.items()}
        self.right = self.missed = 0
        self.gaps = 0                                           # empty cells read as the other side

    def of(self, r: dict[str, str]) -> tuple[bool | None, str]:
        """(right, or None, and then why not)."""
        cell = lambda c: str(r.get(c) or "").strip() if c else ""  # noqa: E731
        raw, given, key = cell(self.col), cell(self.given), cell(self.key)
        even = verdict.same(given, key) if given and key and not verdict.blank(given) else None
        if self.paired:
            a, b = self.pro.get(raw, False), self.anti.get(cell(self.con), False)
            ok = None if a == b else a
            if ok is None:
                return None, LEFT["both"] if a else NONE["correct"]
        elif raw in self.picks:
            pick = self.picks[raw]
            if pick == "skip":
                return None, LEFT["you"]
            ok = {"true": True, "false": False}.get(str(pick).lower())
            if ok is not None:
                return self.agree(ok, given, key, even, turn=False)
        elif verdict.blank(raw):
            return None, LEFT["blank"]
        elif not raw and self.means.get("") is None:
            if verdict.blank(given):
                return None, LEFT["blank"]
            if not given or not key:
                return None, NONE["correct"]
            if even is None:
                return None, LEFT["compare"]
            return even != self.flip, ""
        else:
            ok = self.means.get(raw)
            self.gaps += not raw and ok is not None
        if ok is None:
            return None, WHY["correct"]
        return self.agree(ok, given, key, even, turn=True)

    def agree(self, ok: bool, given: str, key: str, even: bool | None, turn: bool) -> tuple[bool | None, str]:
        ok = ok != (turn and self.flip)
        if not ok and self.some and verdict.blank(given):
            return None, LEFT["blank"]                          # some sites print a skipped question as a miss
        return (None, LEFT["clash"]) if even is not None and ok != even else (ok, "")


def totals_line(r: dict[str, str], col: str | None) -> bool:
    """"Total", "Overall": the foot of a table. Not when its result is as plain as any other row's: "Averages" is a topic."""
    said = verdict.tidy(r.get(col or ""))
    return any(TOTALS.fullmatch(str(v).strip()) for v in r.values()) and not (said in verdict.SAYS or verdict.MARKS.get(said, ("digit",))[0] not in ("digit", "share"))


def when(raw: str, tz: Any, day_first: bool) -> datetime | None:
    s = re.sub(r"\s+", " ", raw.strip().replace(",", " ")).strip()
    if re.fullmatch(r"\d{10}(\d{3})?", s):
        return datetime.fromtimestamp(int(s[:10]), timezone.utc)
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        bare = len(s) <= 10
    except ValueError:
        s2, d, bare = re.sub(r"^(\d+)[.-](\d+)[.-](\d{4})", r"\1/\2/\3", s), None, False
        for f in sorted(FORMS, key=lambda f: f.startswith("%d/%m") != day_first and "/" in f and f[0:2] in ("%d", "%m")):
            for c in CLOCKS:
                try:
                    d, bare = datetime.strptime(s2, f + c), not c
                    break
                except ValueError:
                    continue
            if d:
                break
    if not d:
        return None
    if bare:
        d = d.replace(hour=12)
    try:
        return (d if d.tzinfo else d.replace(tzinfo=tz)).astimezone(timezone.utc) if 1970 < d.year < 2200 else None
    except (OverflowError, ValueError):
        return None


def seconds_of(raw: str, unit: float | None = 1) -> int | None:
    """`unit` is how many seconds a plain number stands for. None: nobody can say, so it is left out."""
    s = raw.strip().lower()
    if m := re.fullmatch(r"(?:(\d+):)?(\d+):(\d{1,2})(?:\.\d+)?", s):
        n = int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])
    elif m := re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*m(?:in\w*)?\.?)?\s*(?:(\d+(?:\.\d+)?)\s*s(?:ec\w*)?\.?)?", s) if s else None:
        n = round(float(m[1] or 0) * 60 + float(m[2] or 0))
    elif re.fullmatch(r"\d+(\.\d+)?", s) and unit:
        n = round(float(s) * unit)
    else:
        return None
    return n if 0 < n <= 7200 else None


def unit_of(heading: str, cells_: list[str]) -> float | None:
    """What a plain number under this heading counts. "Time spent (min)" says. With nothing said, small numbers could be minutes, so they are not guessed at."""
    w = set(re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", heading).lower()))
    if w & {"ms", "millis", "milliseconds", "msec"}:
        return .001
    if w & {"s", "sec", "secs", "second", "seconds"} or norm(heading) in {"timesec", "timeseconds"}:
        return 1
    if w & {"m", "min", "mins", "minute", "minutes"}:
        return 60
    plain = sorted(float(c) for c in cells_ if re.fullmatch(r"\d+(\.\d+)?", c.strip()))
    return 1 if plain and plain[len(plain) // 2] >= 15 and all(p == int(p) for p in plain) else None


def read_rows(rec: Record, rows: list[dict[str, str]], mapping: dict[str, Any], source: str, results: Results | None = None, reads: list[str] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(good rows ready to save, unclear ones with why). Every row is in one or the other. `reads` gets each row's result as it is read here, for the page to show."""
    said = mapping.get("fixed") or {}                           # what they told us because the file does not say: the day, the test
    cols, vals, good, bad = mapping.get("columns") or {}, mapping.get("values") or {}, [], []
    results = results or Results(rows, mapping)
    levels = [str(r.get(cols.get("difficulty", ""), "")) for r in rows]
    five = max((float(x) for x in levels if re.fullmatch(r"\d(\.\d+)?", x)), default=0) > 4
    unit = unit_of(cols.get("seconds", ""), [str(r.get(cols.get("seconds", ""), "") or "") for r in rows])
    dated = any(str(r.get(cols.get("at", ""), "") or "").strip() for r in rows)
    exam_cols = {c for c in (rows[0] if rows else {}) if {w.lower() for w in re.findall(r"[A-Za-z][a-z]*|[A-Z]+", c)} & {"exam", "test", "course", "program", "product"}} | {cols.get("set")} - {None}
    topics, lines = {norm(w) or w: t for w, t in reversed((vals.get("type") or {}).items())}, {}
    leave, fix = set(mapping.get("skip") or []), mapping.get("fix") or {}                          # rows they left out or put right while looking it over
    for i, r in enumerate(rows, 1):
        verdict_, no = results.of(r)
        ok = {"true": True, "false": False}.get(str(fix.get(str(i))), verdict_)
        if ok is not None and i not in leave:
            results.right, results.missed = results.right + ok, results.missed + (not ok)
        if reads is not None:
            reads.append("" if ok is None else str(ok).lower())
        if i in leave:
            bad.append({"row": i, "field": "correct", "value": "", "why": LEFT["you"]})
            continue
        get = lambda f: str(r.get(cols[f], "") or "").strip() if cols.get(f) else ""  # noqa: E731,B023
        why: list[tuple[str, str, str]] = []
        raw = get("type")
        scope, sure = (vals.get("type") or {}).get(raw) or topics.get(norm(raw) or raw), True
        if raw and (not scope or not agrees(rec, scope, get("section"))):
            scope, sure = guess_type(rec, raw, get("section"))
        if not scope or "." not in scope or not rec.names(scope):
            why.append(("type", raw, WHY["type"] if raw else NONE["type"]))
        elif not sure:
            why.append(("type", raw, "A topic in two sections. Pick one."))
        raw = get("correct")
        given, key = get("given") or None, get("key") or None
        if ok is None and no in (LEFT["blank"], LEFT["you"]):
            why = [("correct", raw, no)]
        elif ok is None:
            why.append(("given", f"{given}, {key}", no) if no in (LEFT["clash"], LEFT["compare"]) else ("correct", raw, no))
        if why and (not raw or not scope) and totals_line(r, cols.get("correct")):   # a total has no topic or no result. A topic called "Averages" has both
            why = [("correct", raw, LEFT["sums"])]
        if away := next((x for c in exam_cols if (x := other_exam(rec.pack.id, r.get(c)))), None) or other_site(rec.pack.id, get("url")):
            why = [("exam", away, f"For the {away}, and this record is for the {rec.pack.id.split('-')[0].upper()}.")]
        own = get("at")
        raw = own or str(said.get("at") or "")
        at = when(raw, rec.tz, bool(mapping.get("day_first"))) if raw else rec.now
        if not raw and dated:
            why.append(("at", raw, NONE["at"]))
        elif at is None or at > rec.now + timedelta(days=1):
            why.append(("at", raw, WHY["at"] if at is None else "In the future."))
        if why:
            bad += [{"row": i, "field": f, "value": v, "why": w} for f, v, w in why]
            continue
        if get("id") and get("set") and (first := lines.setdefault(tuple(r.values()), i)) != i:       # it names its question, so it is one answer
            bad.append({"row": i, "field": "id", "value": get("id"), "why": f"The same line as row {first}. Counted once."})
            continue
        lvl = get("difficulty").lower()
        diff = HARD.get(lvl) or (min(4, max(1, round((float(lvl) - 1) * .75 + 1) if five else round(float(lvl)))) if re.fullmatch(r"\d(\.\d+)?", lvl) else None)
        clock = get("timed").lower()
        good.append({"site": source, "scope": scope, "correct": ok, "given": given, "key": key, "difficulty": diff, "seconds": seconds_of(get("seconds"), unit), "at": iso_utc(at),
                     "timed": clock in ("section", "timed", "full_test", "test") or yes_no(clock) is True, "url": get("url") or None, "note": get("note") or None, "set": (get("set") if norm(get("set")) not in EXAMS else "") or str(said.get("set") or "").strip()[:80] or None, "ref": get("id") or None, "section": get("section") or None,
                     "day": rec.day(iso_utc(at)).isoformat(), "undated": not own, "row": i, "aid": "i" + secrets.token_hex(9)})
    return good, bad


def already(rec: Record, rows: list[dict[str, Any]], again: bool = False, but: set[str] = frozenset()) -> set[int]:      # type: ignore[assignment]
    """Which of these rows are on record, by position. The same day, topic and result, and nothing that says otherwise: a file's name and the columns someone happened to match do not count.
    Two rows alike are two answers, so each answer on record matches one row.
    When the file or the record has no date of its own, the day someone typed proves nothing. Then the same question of the same test is the same answer, unless they say they did it `again`. `but`: answers not to compare with."""
    from smudge import prep_sites
    listed: dict[str, bool] = {}
    known, have, spots, running = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    bare = lambda at: datetime.fromisoformat(at).astimezone(rec.tz).strftime("%H:%M:%S") == "12:00:00"  # noqa: E731
    top = lambda scope: ".".join(scope.split(".")[:2])  # noqa: E731

    def keyed(x: dict[str, Any]) -> dict[str, Any]:
        """Everything compared, made comparable once."""
        site = norm(x["site"])
        if site not in listed:
            listed[site] = prep_sites.by_name(str(x["site"] or "")) is not None
        return {"scope": x["scope"], "at": x["at"], "bare": bare(x["at"]), "site": site, "undated": x["undated"], "day": x["day"], "set": place(x["set"]), "section": norm(x["section"]), "ref": norm(x["ref"]), "given": norm(x["given"]),
                "pinned": pinned(x["ref"], x["set"]), "used": False}

    for a in rec.con.execute("SELECT a.id, a.answered_at, a.correct, a.given_json, q.type, q.subtype, q.source_json FROM answers a JOIN questions q ON q.id = a.question_id WHERE a.exam_id = ? AND a.source != 'app'", (rec.pack.id,)):
        if a["id"] in but:
            continue
        src, day, ok = json.loads(a["source_json"] or "{}"), rec.day(a["answered_at"]).isoformat(), bool(a["correct"])
        h = keyed({"scope": f"{a['type']}.{a['subtype']}" if a["subtype"] else a["type"], "set": src.get("test"), "section": src.get("section"), "ref": src.get("ref"), "given": a["given_json"] and json.loads(a["given_json"]), "at": a["answered_at"],
                   "site": src.get("name"), "undated": bool(src.get("undated")), "day": day})
        have[day, ok, top(h["scope"])].append(h)
        if h["ref"] and h["set"]:
            spots[day, ok, h["set"], h["ref"]].append(h)
        if h["pinned"]:
            known[h["set"], h["ref"]].append(h)
        if src.get("so_far"):
            running[h["site"], ok, top(h["scope"])].append(h)
    out: set[int] = set()

    def same(r: dict[str, Any], h: dict[str, Any]) -> int:
        """How many details agree. -1 when one does not."""
        n = 0
        if r["scope"] != h["scope"] and r["scope"].count(".") == h["scope"].count(".") == 2:
            return -1                                           # two sub-topics. A topic and one of its own can be the same answer, brought in two ways
        for f in ("set", "section", "ref", "given"):
            if r[f] and h[f]:
                if r[f] != h[f]:
                    return -1
                n += 1
        if r["site"] != h["site"] and listed[r["site"]] and listed[h["site"]] and not r["set"].startswith("preptest"):
            return -1                                           # two sites we know: two answers, unless it is the same official test
        if not r["bare"] and not h["bare"] and not (r["at"] == h["at"] or r["at"][:16] == h["at"][:16] and "00" in (r["at"][17:19], h["at"][17:19])):
            return -1                                           # one file may leave the seconds out
        return n

    def samequestion(r: dict[str, Any], h: dict[str, Any]) -> bool:
        if h["used"] or not (r["undated"] or h["undated"] and r["day"] <= h["day"]) or r["section"] and h["section"] and r["section"] != h["section"]:
            return False
        return r["site"] == h["site"] or r["set"].startswith("preptest")

    for i, raw in enumerate(rows):
        r = keyed(raw)
        hit = next((h for h in known.get((r["set"], r["ref"]), []) if samequestion(r, h)), None) if r["pinned"] and not again else None
        if not hit:
            best = -1
            near = have.get((r["day"], raw["correct"], top(r["scope"])), []) + (spots.get((r["day"], raw["correct"], r["set"], r["ref"]), []) if r["set"] and r["ref"] else [])
            for h in near:
                if not h["used"] and (n := same(r, h)) > best:
                    best, hit = n, h
                    if n == sum(bool(r[f]) for f in ("set", "section", "ref", "given")):
                        break                                   # nothing could agree more
        if not hit and not again:                               # part of a running total typed in on that day or later
            hit = next((h for h in running.get((r["site"], raw["correct"], top(r["scope"])), []) if not h["used"] and r["day"] <= h["day"]), None)
        if hit:
            hit["used"] = True
            out.add(i)
    return out


def look_alikes(rec: Record, rows: list[dict[str, Any]], here: set[int], but: set[str] = frozenset()) -> tuple[set[int], dict[str, Any] | None]:      # type: ignore[assignment]
    """A list with no dates of its own and no test name, that looks like one brought in before on another day: (the rows that match, what to ask). Nothing in it can settle that, so the student does."""
    loose = [i for i, r in enumerate(rows) if r["undated"] and i not in here]
    if len(loose) < LOOKS_LIKE:
        return set(), None
    olds: dict[str, list[Any]] = defaultdict(list)
    for a in rec.con.execute("SELECT a.id, a.import_id, a.answered_at, a.correct, a.given_json, q.type, q.subtype, q.source_json, i.created_at FROM answers a JOIN questions q ON q.id = a.question_id JOIN imports i ON i.id = a.import_id WHERE a.exam_id = ?", (rec.pack.id,)):
        if a["id"] not in but:
            olds[a["import_id"]].append(a)
    best: tuple[set[int], dict[str, Any] | None] = (set(), None)
    for past in olds.values():
        left: dict[Any, list[Any]] = defaultdict(list)
        for a in past:
            src = json.loads(a["source_json"] or "{}")
            if not src.get("so_far") and norm(src.get("name")) == norm(rows[0]["site"]):
                left[bool(a["correct"]), a["type"], norm(src.get("ref"))].append((place(src.get("test")), norm(a["given_json"] and json.loads(a["given_json"]))))
        size, hit = sum(map(len, left.values())), set()
        for i in loose:
            r = rows[i]
            spot = left.get((r["correct"], ".".join(r["scope"].split(".")[:2]), norm(r["ref"])), [])
            k = next((k for k, (t, g) in enumerate(spot) if not (t and r["set"] and t != place(r["set"])) and not (g and norm(r["given"]) and g != norm(r["given"]))), None)
            if k is not None:
                spot.pop(k)
                hit.add(i)
        if len(hit) >= LOOKS_LIKE and len(hit) >= .8 * min(size, len(loose)) and len(hit) > len(best[0]):
            best = hit, {"kind": "repeat", "rows": len(hit), "of": len(rows), "at": past[0]["created_at"]}
    return best


def _about(rec: Record, r: dict[str, Any]) -> tuple[str, str | None, str]:
    """(type, subtype, where it came from) as a question keeps them."""
    type_, sub = (r["scope"], None) if r["scope"] in rec.pack.type_by_id else tuple(r["scope"].rsplit(".", 1))
    return type_, sub, json.dumps({"name": r["site"], "url": r["url"], "ref": r["ref"]} | {k: v for k, v in (("test", r["set"]), ("section", r.get("section")), ("undated", r.get("undated")), ("so_far", r.get("so_far"))) if v})


def save(rec: Record, rows: list[dict[str, Any]], import_id: str | None = None) -> dict[str, int]:
    """Write answers done elsewhere, all in the caller's one transaction. A row already here is skipped."""
    con, exam, now = rec.con, rec.pack.id, iso_utc(rec.now)
    have = {r[0] for r in con.execute("SELECT id FROM answers WHERE exam_id = ?", (exam,))}
    fresh = sorted((r for r in rows if r["aid"] not in have), key=lambda r: r["at"])
    met = {r[0] for r in con.execute("SELECT DISTINCT family FROM exposures")}
    qs, ans, exp, rev = {}, [], [], []
    for r in fresh:
        type_, sub, about = _about(rec, r)
        qid = "log-" + (hashlib.sha256(f"{r['site']}|{r['ref']}|{r['set'] or ''}|{r.get('section') or ''}|{r['scope']}{'' if pinned(r['ref'], r['set']) else '|' + r.get('day', r['at'][:10])}".encode()).hexdigest()[:16] if r["ref"] else r["aid"])
        fam = f"i:{qid}"
        qs[qid] = (qid, exam, rec.names.section[r["scope"]], type_, sub, r["difficulty"] or 2, "guess" if r["difficulty"] else "none", json.dumps(r["key"]) if r["key"] else None, about, fam, fam, now)
        given = json.dumps(r["given"]) if r["given"] else None
        ans.append((r["aid"], qid, fam, exam, f"{r['site']}:{r['set'] or r['at'][:10]}", r["at"], given, int(r["correct"]), r["seconds"], "section" if r["timed"] else "untimed",
                    "section" if r["timed"] else "drill", int(fam not in met), r["site"], import_id))
        exp.append((fam, qid, r["at"], int(r["correct"]), import_id))
        met.add(fam)
        if r["note"] or r.get("cause"):
            rev.append((r["aid"], r.get("cause"), r["note"], now))
    con.executemany("INSERT OR IGNORE INTO families(id, exam_id, kind) VALUES (?, ?, 'item')", [(q[9], exam) for q in qs.values()])
    con.executemany("INSERT OR IGNORE INTO questions(id, exam_id, section, type, subtype, difficulty, difficulty_basis, key_json, origin, source_json, family, hash, playable, created_at) VALUES (?,?,?,?,?,?,?,?,'logged',?,?,?,0,?)", qs.values())
    con.executemany("INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, given_json, correct, seconds, clock, mode, first_sight, source, import_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ans)
    con.executemany("INSERT INTO exposures(family, question_id, at, kind, correct, import_id) VALUES (?, ?, ?, 'external', ?, ?)", exp)
    con.executemany("INSERT INTO reviews(answer_id, cause, note, created_at) VALUES (?, ?, ?, ?)", rev)
    return {"added": len(ans), "missed": sum(not r["correct"] for r in fresh)}


def log(rec: Record, answers: list[dict[str, Any]]) -> dict[str, int]:
    """Results typed in or sent by a connector: LogOne[]."""
    out = []
    for i, a in enumerate(answers[:5000], 1):
        scope, at = str(a.get("scope") or ""), when(str(a["at"]), rec.tz, False) if a.get("at") else rec.now
        if "." not in scope or not rec.names(scope):
            raise ApiError(400, f"Answer {i}: pick a topic.")
        if not isinstance(a.get("correct"), bool):
            raise ApiError(400, f"Answer {i}: say if it was right.")
        if not at or at > rec.now + timedelta(days=1):
            raise ApiError(400, f"Answer {i}: that date is not readable.")
        cause = a.get("cause") or None
        if cause and cause != "unsure":
            rec.pack.require_cause(cause, rec.names.section[scope])
        diff = a.get("difficulty")
        out.append({"site": str(a.get("site") or "Logged").strip()[:60], "scope": scope, "correct": a["correct"], "given": a.get("given") or None, "key": a.get("key") or None, "seconds": a.get("seconds") or None,
                    "difficulty": diff if diff in rec.pack.difficulty_levels else None, "at": iso_utc(at), "timed": bool(a.get("timed")), "url": a.get("url") or None, "note": a.get("note") or None, "set": None,
                    "ref": a.get("ref") or None, "cause": cause, "aid": "l" + secrets.token_hex(9) if not a.get("ref") else "l" + hashlib.sha256(f"{a.get('site')}|{a['ref']}|{iso_utc(at)}".encode()).hexdigest()[:18]})
    iid = _entry(rec, str(out[0]["site"]), "Typed in: " + ", ".join(list(dict.fromkeys(rec.names(r["scope"]) or r["scope"] for r in out))[:3])) if out else None
    return _close(rec, iid, save(rec, out, iid), len(out)) if iid else {"added": 0, "missed": 0}


def _entry(rec: Record, site: str, name: str) -> str:
    """A saved import with nothing in it yet, so what is typed in can be listed and taken out like a file."""
    iid = "i" + secrets.token_hex(6)
    rec.con.execute("INSERT INTO imports(id, state, source, name, file_hash, created_at) VALUES (?, 'saved', ?, ?, ?, ?)", (iid, site[:60], name[:120], iid, iso_utc(rec.now)))
    return iid


def _close(rec: Record, iid: str, done: dict[str, int], n: int) -> dict[str, Any]:
    if not done["added"]:
        rec.con.execute("DELETE FROM imports WHERE id = ?", (iid,))
        return done
    rec.con.execute("UPDATE imports SET rows_added = ?, rows_skipped = ? WHERE id = ?", (done["added"], n - done["added"], iid))
    return done | {"import_id": iid}


def totals(rec: Record, site: str, rows: list[dict[str, Any]], at: str | None = None, so_far: bool = False, timed: bool = False, minutes: float | None = None) -> dict[str, Any]:
    """Right and total by topic, as a site's progress page shows them. With `so_far` they are running totals: only what is new since the last ones is added, so typing them in again next week never doubles."""
    site = site.strip()[:60]
    day = when(at, rec.tz, False) if at else rec.now
    if not site or not isinstance(rows, list) or not rows:
        raise ApiError(400, "Say which site, and fill in at least one topic.")
    if not day or day > rec.now + timedelta(days=1):
        raise ApiError(400, "That date is not readable.")
    out: list[dict[str, Any]] = []
    lower, seen = [], set()
    for x in rows[:300]:
        scope, right, n = str(x.get("scope") or ""), x.get("right"), x.get("n")
        name = rec.names(scope)
        if "." not in scope or not name or scope in seen:
            raise ApiError(400, f"{name or 'A row'} is there twice." if scope in seen else "Pick a topic for each row.")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (right, n)) or not 0 <= right <= n <= 5000:     # type: ignore[operator]
            raise ApiError(400, f"{name}: right cannot be more than the total.")
        seen.add(scope)
        if so_far:
            type_, sub = (scope, None) if scope in rec.pack.type_by_id else tuple(scope.rsplit(".", 1))
            had = rec.con.execute("SELECT count(*), coalesce(sum(a.correct), 0) FROM answers a JOIN questions q ON q.id = a.question_id WHERE a.exam_id = ? AND a.source != 'app' AND lower(json_extract(q.source_json, '$.name')) = lower(?)"
                                  " AND q.type = ? AND (? IS NULL OR q.subtype = ?)", (rec.pack.id, site, type_, sub, sub)).fetchone()
            new_right, new_wrong = right - had[1], n - right - (had[0] - had[1])                                           # type: ignore[operator]
            if new_right < 0 or new_wrong < 0:
                lower.append({"scope": scope, "name": name, "have": had[0], "have_right": had[1]})
                continue
        else:
            new_right, new_wrong = right, n - right                                                                        # type: ignore[operator]
        out += [{"site": site, "scope": scope, "correct": k < new_right, "given": None, "key": None, "seconds": None, "difficulty": None, "at": iso_utc(day), "timed": timed, "url": None, "note": None, "set": None,
                 "ref": None, "undated": True, "so_far": so_far, "aid": "t" + secrets.token_hex(9)} for k in range(new_right + new_wrong)]
    if minutes and out and not so_far:
        each = round(minutes * 60 / len(out))
        out = [r | {"seconds": each if 0 < each <= 7200 else None} for r in out]
    if not out:
        return {"added": 0, "missed": 0, "lower": lower}
    iid = _entry(rec, site, "Totals typed in")
    return _close(rec, iid, save(rec, out, iid), len(out)) | {"lower": lower}


# ---- drafts ----
def two_ways(rows: list[dict[str, str]], m: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """"Correct" in the same words as "Your answer" can be the key, or say "was I right?". (The mapping as they answered it, None), or (the mapping, what to ask).
    A separate column with the result leaves nothing to ask."""
    cols = m.get("columns") or {}
    given, c = cols.get("given") or "", cols.get("key") or cols.get("correct") or ""
    if not given or not c or cols.get("key") and cols.get("correct") or cols.get("wrong") or not verdict.is_key(c, [r.get(c) for r in rows], [r.get(given) for r in rows]):
        return m, None
    said = m.get("correct_is") or {}
    if said.get("column") == c and said.get("as") in ("key", "mark"):
        return m | {"columns": {f: x for f, x in cols.items() if f not in ("key", "correct")} | {"key" if said["as"] == "key" else "correct": c}}, None
    each = [{"given": a, "correct": b, "key": verdict.same(a, b), "mark": verdict.yes_no(b)} for r in rows if (a := str(r.get(given) or "").strip()) and (b := str(r.get(c) or "").strip()) and not verdict.blank(a) and not verdict.blank(b)]
    show: list[dict[str, Any]] = []
    for x in sorted(each, key=lambda x: x["key"] == x["mark"]):                 # the rows that tell the two apart, each once
        if x not in show and len(show) < 2:
            show.append(x)
    return m, {"kind": "key", "column": c, "given": given, "rows": show} | {k: {"right": sum(x[k] is True for x in each), "missed": sum(x[k] is False for x in each)} for k in ("key", "mark")}


class Look:
    """A draft read with a mapping: what would go in, what would not and why, and what has to be asked first. The page, the command line and `commit` all go by this one reading."""

    def __init__(self, rec: Record, r: Any, m: dict[str, Any], but: set[str] = frozenset(), days: dict[int, str] | None = None) -> None:      # type: ignore[assignment]
        kept = json.loads(r["rows_json"] or '{"columns": [], "rows": []}')
        self.rows, self.reads = kept["rows"], []
        m, either = two_ways(self.rows, m)
        self.results = Results(self.rows, m, bool(kept.get("ask")), bool(kept.get("read_by") or kept.get("marks")))
        self.good, self.bad = read_rows(rec, self.rows, m, r["source"], self.results, self.reads)
        for g in self.good:
            if days and g["row"] in days and g["undated"] and not (m.get("fixed") or {}).get("at"):
                g["at"] = days[g["row"]]                        # they gave the day the first time
                g["day"] = rec.day(g["at"]).isoformat()
        again = m.get("again")
        fresh = [k for k, g in enumerate(self.good) if g["row"] not in (days or {})]        # the rest are being read again, not added
        self.here = {fresh[k] for k in already(rec, [self.good[k] for k in fresh], again is True, but)}
        self.asks: list[dict[str, Any]] = []
        x = self.results
        if either:
            self.asks.append(either)
        elif x.ask and x.right + x.missed:
            self.asks.append({"kind": "result", "column": x.name, "missed": x.missed, "right": x.right, "empty": x.gaps, "reads": {} if x.paired or not x.col else {k: [v for v, b in x.means.items() if v and b is want][:3] for k, want in (("missed", False), ("right", True))}})
        order = day_order(rec, self.rows, (m.get("columns") or {}).get("at"))
        if order and not order["sure"] and not m.get("dates_sure"):
            self.asks.append({"kind": "dates", "example": order["example"], "month": order["month"], "day": order["day"]})
        if again is not True:
            like, ask = look_alikes(rec, self.good, self.here | set(range(len(self.good))) - set(fresh), but)
            self.here |= like
            if ask and again is None:
                self.asks.append(ask)
        if (kept.get("exam") or rec.pack.id) != rec.pack.id:
            self.asks = [{"kind": "exam", "exam": kept["exam"].split("-")[0].upper()}]
        first: dict[int, str] = {}
        for b in self.bad:
            first.setdefault(b["row"], b["why"] if not b["why"].startswith("The same line") else "The same line as another row. Counted once.")
        self.left = [{"why": w, "rows": n} for w, n in Counter(first.values()).most_common()] + [{"why": w, "rows": n} for w, n in (kept.get("lost") or {}).items() if n]
        self.unclear = len(first)


def question(ask: dict[str, Any]) -> str:
    """The same question the page asks, for a place with no page."""
    if ask["kind"] == "result":
        how = ", ".join(f"“{v}” is {'a miss' if k == 'missed' else 'right'}" for k, vs in ask["reads"].items() for v in vs)
        return f"{ask['missed']} missed, {ask['right']} right. Is that correct?" + (f" Under “{ask['column']}”, {how}." if how else "")
    if ask["kind"] == "key":
        rows = lambda k: "; ".join(f"you put {x['given']}, it says {x['correct']}: {'right' if x[k] else 'a miss' if x[k] is False else 'no result'}" for x in ask["rows"])  # noqa: E731
        return f"Is “{ask['column']}” the right answer ({rows('key')}), or does it say whether you were right ({rows('mark')})?"
    if ask["kind"] == "dates":
        return f"Is {ask['example']} the day {ask['month']} or {ask['day']}?"
    if ask["kind"] == "repeat":
        return f"{ask['rows']} of these match a list brought in before. Are they the same answers?"
    return f"This was brought in for the {ask['exam']}. Switch to that test to add it."


def draft_out(rec: Record, r: Any, sample: bool = True) -> dict[str, Any]:
    rows, m = json.loads(r["rows_json"] or '{"columns": [], "rows": []}'), json.loads(r["mapping_json"] or "{}")
    good, bad, here, left = [], [], 0, rows.get("left") or []
    extra: dict[str, Any] = {}
    if r["state"] == "draft":
        look = Look(rec, r, m)
        good, bad, here, left = look.good, look.bad, len(look.here), look.left
        days = [g["day"] for g in good if not g["undated"]]
        old = _before(rec, r)
        x = look.results
        extra = {"unclear_rows": look.unclear, "words": words_of(rec, rows["rows"], m, x) if sample else [], "before": {"id": old["id"], "added": old["rows_added"], "at": old["created_at"]} if old else None,
                 "dates": {"from": min(days), "to": max(days), "undated": sum(g["undated"] for g in good) + sum(b["why"] == NONE["at"] for b in bad), "day_first": bool(m.get("day_first"))} if days else None,
                 "asks": look.asks, "waiting": len(good) - here if look.asks else 0, "result": {"column": x.name, "missed": x.missed, "right": x.right, "asked": x.doubt, "flip": x.flip} if x.doubt else None,
                 "reads": look.reads[:500] if sample and rows.get("read_by") else None}
    else:
        bad = rows.get("unclear", [])
        extra = {"unclear_rows": rows.get("unclear_rows", len({b["row"] for b in bad}))}
        good = [{"correct": x[0]} for x in rec.con.execute("SELECT correct FROM answers WHERE import_id = ?", (r["id"],))]
    return {"id": r["id"], "name": r["name"] or r["source"], "state": r["state"], "created_at": r["created_at"], "rows": len(rows["rows"]) or r["rows_added"] + r["rows_skipped"], "columns": rows["columns"],
            "sample": rows["rows"][:5] if sample else [], "mapping": {"columns": {}, "values": {}} | m, "ready": len(good) - here if r["state"] == "draft" and not extra["asks"] else 0, "missed": sum(not g["correct"] for g in good), "already": here,
            "unclear": bad[:200], "added": r["rows_added"], "source": r["source"], "undated": r["state"] == "draft" and bool(good or bad) and not (m.get("columns") or {}).get("at"), "left_behind": rows.get("cut", 0), "left_out": left,
            "read_by": rows.get("read_by"), "table": rows["rows"][:500] if sample and rows.get("read_by") else None} | extra


def words_of(rec: Record, rows: list[dict[str, str]], m: dict[str, Any], results: Results) -> list[dict[str, Any]]:
    """Every topic and result word in the file, most used first, with what it is taken for. `sure` false: it names a topic in two sections, so its rows wait for a pick."""
    cols, vals, out = m.get("columns") or {}, m.get("values") or {}, []
    rows = [r for r in rows if not totals_line(r, cols.get("correct"))]
    for field in ("type", "correct"):
        if not cols.get(field) or field == "correct" and results.paired:
            continue
        said = [str(r.get(cols[field]) or "").strip() for r in rows]
        told = {v: b if b is None or not results.flip else not b for v, b in results.means.items()} if field == "correct" else {}
        same = one_spelling(said) if field == "type" else {}
        beside: dict[str, set[str]] = {}                        # the sections a word comes under: "Inference" is clear when its row says which section it is
        for x, r in zip(said, rows if field == "type" and cols.get("section") else []):
            beside.setdefault(same.get(x, x), set()).add(str(r.get(cols["section"]) or "").strip())
        for v, n in Counter(same.get(x, x) for x in said).most_common():
            if v and not (field == "correct" and verdict.blank(v)):
                mine = (vals.get(field) or {}).get(v)
                to, sure = (mine, True) if mine else guess_type(rec, v) if field == "type" else (None if told.get(v) is None else str(told[v]).lower(), True)
                if not mine and not sure and (each := [guess_type(rec, v, h) for h in sorted(beside.get(v, ()))]) and all(t and ok for t, ok in each):
                    to, sure = each[0]
                out.append({"field": field, "value": v, "to": to, "rows": n, "sure": sure})
    return out


def row(rec: Record, iid: str) -> Any:
    r = rec.con.execute("SELECT * FROM imports WHERE id = ? AND kind = 'answers'", (iid,)).fetchone()
    if not r:
        raise ApiError(404, "That import is not here any more.")
    return r


def draft(rec: Record, name: str, text: str, source: str | None = None) -> dict[str, Any]:
    got = table(text)
    return draft_rows(rec, name, *got, source, got=got)


def draft_rows(rec: Record, name: str, columns: list[str], rows: list[dict[str, str]], source: str | None = None, fixed: dict[str, str] | None = None, read_by: str | None = None, got: incoming.Table | None = None) -> dict[str, Any]:
    """Rows to look over. Nothing counts until they are saved. A site's question text never gets this far."""
    got = incoming.unlabel(got or incoming.Table(columns, rows))         # it also knows what did not make it into the rows
    columns, rows = got
    lost = dict(got.lost)
    if (over := len(rows) - incoming.MAX_ROWS) > 0:
        lost[f"Past the {incoming.MAX_ROWS:,} rows one file can bring. Split it and bring the rest."] = over
    columns, rows, cut = incoming.without_questions(columns, rows)
    if not rows or not columns:
        raise ApiError(400, "There are no rows in that.", "It needs one line per answer.")
    iid, body = "i" + secrets.token_hex(6), json.dumps([columns, rows], ensure_ascii=False)
    rec.con.execute("DELETE FROM imports WHERE kind = 'answers' AND state = 'draft' AND created_at < ?", (iso_utc(rec.now - timedelta(days=7)),))
    rec.con.execute("INSERT INTO imports(id, source, name, file_hash, mapping_json, rows_json, created_at) VALUES (?,?,?,?,?,?,?)",
                    (iid, (source or re.sub(r"\.\w+$", "", name) or "File")[:60], name[:120], hashlib.sha256(body.encode()).hexdigest()[:16], json.dumps(guess(rec, columns, rows) | ({"fixed": fixed} if fixed else {})),
                     json.dumps({"columns": columns, "rows": rows, "cut": cut, "read_by": read_by, "lost": lost, "ask": got.ask, "marks": got.marks, "exam": rec.pack.id}), iso_utc(rec.now)))
    return draft_out(rec, row(rec, iid))


def _before(rec: Record, r: Any) -> Any:
    """The last time this same file was added, for this exam."""
    return rec.con.execute("SELECT * FROM imports i WHERE file_hash = ? AND state = 'saved' AND id != ? AND EXISTS (SELECT 1 FROM answers a WHERE a.import_id = i.id AND a.exam_id = ?) ORDER BY created_at DESC, rowid DESC", (r["file_hash"], r["id"], rec.pack.id)).fetchone()


def _aid(iid: str, n: int) -> str:
    """An answer is known by its import and its row, so a second reading of the same file can find it."""
    return "i" + hashlib.sha256(f"{iid}|{n}".encode()).hexdigest()[:18]


def commit(rec: Record, iid: str, mapping: dict[str, Any] | None, keep: bool, replace: bool = False) -> dict[str, Any]:
    """Check a mapping, or with `keep` save the good rows. Nothing is saved while there is something to ask. `replace` puts this reading of the file in place of the last one."""
    r = row(rec, iid)
    if r["state"] != "draft":
        return draft_out(rec, r)
    if mapping:
        rec.con.execute("UPDATE imports SET mapping_json = ? WHERE id = ?", (json.dumps(mapping), iid))
    if not keep:
        return draft_out(rec, row(rec, iid))
    kept, m = json.loads(r["rows_json"]), mapping or json.loads(r["mapping_json"])
    old = _before(rec, r) if replace else None
    into, had = (old["id"] if old else iid), {}
    if old:
        had = {a["id"]: a for a in rec.con.execute("SELECT * FROM answers WHERE import_id = ?", (old["id"],))}
    spot = {_aid(into, n): n for n in range(1, len(kept["rows"]) + 1)} if had else {}
    if had and not any(a in spot for a in had):
        raise ApiError(409, "That import cannot be matched row by row.", "Undo it on Sources, then add this one.")
    look = Look(rec, r, m, set(had), {spot[a]: h["answered_at"] for a, h in had.items() if a in spot})
    if look.asks:
        raise ApiError(409, question(look.asks[0]), "Nothing is saved until you say.", code="confirm")
    new = [g | {"aid": _aid(into, g["row"])} for k, g in enumerate(look.good) if k not in look.here and _aid(into, g["row"]) not in had]
    changed = [g | {"aid": a} for g in look.good if (a := _aid(into, g["row"])) in had]
    for g in changed:
        _reread(rec, had[g["aid"]], g)
    gone = [_aid(into, n) for n in m.get("skip") or [] if isinstance(n, int) and _aid(into, n) in had]
    for a in gone:                                              # they said to leave it out. One with a note of theirs stays
        if not rec.con.execute("SELECT 1 FROM reviews WHERE answer_id = ?", (a,)).fetchone():
            rec.con.execute("DELETE FROM exposures WHERE id = (SELECT id FROM exposures WHERE import_id = ? AND question_id = ? AND at = ? LIMIT 1)", (into, had[a]["question_id"], had[a]["answered_at"]))
            rec.con.execute("DELETE FROM answers WHERE id = ?", (a,))
    done = save(rec, new, into)
    _teach(rec, (m.get("values") or {}).get("type") or {})
    total = rec.con.execute("SELECT count(*) FROM answers WHERE import_id = ?", (into,)).fetchone()[0]
    rec.con.execute("UPDATE imports SET state = 'saved', mapping_json = ?, rows_json = ?, rows_added = ?, rows_skipped = ? WHERE id = ?",
                    (json.dumps(m), json.dumps({"columns": kept["columns"], "rows": [], "unclear": look.bad[:200], "unclear_rows": look.unclear, "left": look.left}), total, len(kept["rows"]) - total, into))
    if old:
        rec.con.execute("DELETE FROM imports WHERE id = ?", (iid,))
        _sweep(rec)
    out = draft_out(rec, row(rec, into))
    return out | {"replaced": {"changed": len(changed), "added": done["added"], "kept": len(had) - len(changed) - len(gone)}} if old else out


def _reread(rec: Record, a: Any, g: dict[str, Any]) -> None:
    """An answer already here, as the new reading has it. It stays the same answer, so notes, reviews and cards stay with it."""
    con, (type_, sub, about) = rec.con, _about(rec, g)
    con.execute("UPDATE questions SET section = ?, type = ?, subtype = ?, difficulty = ?, difficulty_basis = ?, key_json = ?, source_json = ? WHERE id = ? AND origin = 'logged'",
                (rec.names.section[g["scope"]], type_, sub, g["difficulty"] or 2, "guess" if g["difficulty"] else "none", json.dumps(g["key"]) if g["key"] else None, about, a["question_id"]))
    con.execute("UPDATE exposures SET at = ?, correct = ? WHERE id = (SELECT id FROM exposures WHERE import_id = ? AND question_id = ? AND at = ? AND correct = ? LIMIT 1)", (g["at"], int(g["correct"]), a["import_id"], a["question_id"], a["answered_at"], a["correct"]))
    con.execute("UPDATE answers SET answered_at = ?, given_json = ?, correct = ?, seconds = ?, clock = ?, mode = ?, session_id = ? WHERE id = ?",
                (g["at"], json.dumps(g["given"]) if g["given"] else None, int(g["correct"]), g["seconds"], "section" if g["timed"] else "untimed", "section" if g["timed"] else "drill", f"{g['site']}:{g['set'] or g['at'][:10]}", a["id"]))
    if g["note"]:
        con.execute("INSERT INTO reviews(answer_id, note, created_at) VALUES (?, ?, ?) ON CONFLICT(answer_id) DO UPDATE SET note = excluded.note WHERE coalesce(reviews.note, '') = ''", (a["id"], g["note"], iso_utc(rec.now)))


def _sweep(rec: Record) -> None:
    rec.con.execute("DELETE FROM questions WHERE origin = 'logged' AND playable = 0 AND id NOT IN (SELECT question_id FROM answers) AND id NOT IN (SELECT question_id FROM cards)")


def undo(rec: Record, iid: str) -> None:
    """Take an import's answers out again, and the questions only it knew."""
    row(rec, iid)
    con = rec.con
    con.execute("DELETE FROM exposures WHERE import_id = ?", (iid,))
    con.execute("DELETE FROM answers WHERE import_id = ?", (iid,))
    _sweep(rec)
    con.execute("UPDATE imports SET state = 'undone', rows_json = NULL WHERE id = ?", (iid,))
