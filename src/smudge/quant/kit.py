"""What every maths template is built from: number formatting, the checks a question must pass, and the order of its choices.

A template is a function from a random source to a `Q`, or None when the numbers came out badly. It works the answer out twice,
by two different methods. `build` refuses the question if they differ. Values are Fractions, never floats.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from fractions import Fraction as F
from random import Random
from typing import Any

from smudge import brand
from smudge.items import _norm

LICENCE = "CC BY 4.0"
OPTIONS = {"gre": 5, "gmat": 5, "sat": 4, "act": 4}
QC = ("Quantity A is greater.", "Quantity B is greater.", "The two quantities are equal.", "The relationship cannot be determined from the information given.")
DS = (
    "Statement (1) ALONE is sufficient, but statement (2) alone is not sufficient.",
    "Statement (2) ALONE is sufficient, but statement (1) alone is not sufficient.",
    "BOTH statements TOGETHER are sufficient, but NEITHER statement ALONE is sufficient.",
    "EACH statement ALONE is sufficient.",
    "Statements (1) and (2) TOGETHER are NOT sufficient.",
)


class KeyMismatch(AssertionError):
    """The two methods disagree. Always a bug in the template."""


# ---- numbers and algebra as text ----
def num(x: Any) -> str:
    """TeX, without the dollar signs: 1{,}200, -\\frac{3}{4}."""
    x = F(x)
    sign, a = ("-" if x < 0 else ""), abs(x)
    top = f"{a.numerator:,}".replace(",", "{,}")
    return sign + (top if a.denominator == 1 else rf"\frac{{{a.numerator}}}{{{a.denominator}}}")


def m(x: Any) -> str:
    """A number or TeX inside dollar signs."""
    return f"${x if isinstance(x, str) else num(x)}$"


def c(x: Any) -> str:
    """An answer choice: digits as digits, other numbers as TeX, words as they are."""
    if isinstance(x, str):
        return x
    x = F(x)
    return f"{x.numerator:,}" if x.denominator == 1 and x >= 0 else m(x)


def dec(x: Any, places: int | None = None) -> str:
    """An exact decimal: 0.125, 1,200, 3.50. Raises when it would have to round."""
    x = F(x)
    p = places if places is not None else next((i for i in range(9) if (x * 10**i).denominator == 1), None)
    if p is None or (x * 10**p).denominator != 1:
        raise ValueError(f"{x} is not a decimal with {places} places")
    n = abs(int(x * 10**p))
    whole, part = divmod(n, 10**p)
    return ("-" if x < 0 else "") + f"{whole:,}" + (f".{part:0{p}d}" if p else "")


def usd(x: Any) -> str:
    x = F(x)
    return rf"\${dec(x)}" if x.denominator == 1 else rf"\${dec(x, 2)}"


def pct(x: Any) -> str:
    return dec(x) + "%"


def par(x: Any) -> str:
    """A number to follow an operator: 5, (-5)."""
    return f"({num(x)})" if x < 0 else num(x)


def fr(a: Any, b: Any) -> str:
    return rf"\frac{{{a}}}{{{b}}}"


def root(x: Any, n: int = 2) -> str:
    return rf"\sqrt{{{x}}}" if n == 2 else rf"\sqrt[{n}]{{{x}}}"


def pw(b: Any, e: Any) -> str:
    return f"{b}^{{{e}}}"


def poly(coefs: Iterable[Any], v: str = "x") -> str:
    """[3, -5, 2] -> 3x^2 - 5x + 2. Highest power first."""
    cs = [F(k) for k in coefs]
    out = ""
    for i, k in enumerate(cs):
        e = len(cs) - 1 - i
        if k == 0:
            continue
        body = ("" if e and abs(k) == 1 else num(abs(k))) + ("" if e == 0 else v if e == 1 else f"{v}^{e}" if e < 10 else f"{v}^{{{e}}}")
        out += (("-" if k < 0 else "") if not out else (" - " if k < 0 else " + ")) + body
    return out or "0"


def lin(a: Any, b: Any, v: str = "x") -> str:
    return poly([a, b], v)


def two(a: Any, b: Any, x: str = "x", y: str = "y") -> str:
    """3x - 2y"""
    left = poly([a, 0], x) if a else ""
    right = poly([abs(F(b)), 0], y)
    return left + ((" - " if b < 0 else " + ") + right if left else ("-" if b < 0 else "") + right)


def signed(x: Any) -> str:
    """+ 3 or - 3, to follow another term."""
    return f"- {num(-F(x))}" if x < 0 else f"+ {num(x)}"


def surd(n: int, times: int = 1) -> str:
    """times * sqrt(n) in lowest terms, as TeX: 6\\sqrt{2}."""
    out, inside = times, n
    d = 2
    while d * d <= inside:
        while inside % (d * d) == 0:
            out, inside = out * d, inside // (d * d)
        d += 1
    if inside == 1:
        return num(out)
    return ("" if out == 1 else num(out)) + root(inside)


def ordinal(n: int) -> str:
    return f"{n}{'th' if n % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def words(n: int) -> str:
    names = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
    return names[n] if 0 <= n < len(names) else str(n)


def plural(n: Any, one: str, many: str | None = None) -> str:
    return f"{dec(n)} {one if n == 1 else many or one + 's'}"


def join(xs: Iterable[Any]) -> str:
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + (", and " if len(xs) > 2 else " and ") + xs[-1]


# ---- people and pieces ----
TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (6, 8, 10), (9, 12, 15), (12, 16, 20), (10, 24, 26), (15, 20, 25), (20, 21, 29), (9, 40, 41)]
PEOPLE = [("Maya", "she", "her"), ("Omar", "he", "his"), ("Priya", "she", "her"), ("Tomas", "he", "his"), ("Lena", "she", "her"), ("Kofi", "he", "his"),
          ("Grace", "she", "her"), ("Hiro", "he", "his"), ("Nadia", "she", "her"), ("Luis", "he", "his"), ("Anika", "she", "her"), ("Ben", "he", "his"),
          ("Rosa", "she", "her"), ("Emeka", "he", "his"), ("Ingrid", "she", "her"), ("Dev", "he", "his"), ("Carla", "she", "her"), ("Yusuf", "he", "his")]


def people(r: Random, n: int = 1) -> list[tuple[str, str, str]]:
    return r.sample(PEOPLE, n)


# ---- small second methods ----
def relate(pairs: Iterable[tuple[Any, Any]]) -> str:
    """The Quantitative Comparison answer when these are the values the two quantities can take."""
    seen = {(a > b) - (a < b) for a, b in pairs}
    if not seen:
        raise KeyMismatch("nothing to compare")
    return "D" if len(seen) > 1 else {1: "A", -1: "B", 0: "C"}[seen.pop()]


def same(f: Callable[[F], Any], g: Callable[[F], Any], at: Iterable[Any] = (2, 3, 5, 7, F(1, 2), -3, 11)) -> bool:
    """Two expressions agree wherever we try them."""
    return all(f(F(x)) == g(F(x)) for x in at)


def only(xs: Iterable[Any]) -> Any:
    """The one solution of a search. Anything else is a bug."""
    xs = list(xs)
    if len(xs) != 1:
        raise KeyMismatch(f"expected one solution, found {xs[:5]}")
    return xs[0]


# ---- a question ----
@dataclass
class Q:
    stem: str
    key: Any
    check: Any
    step: str
    trap: str
    full: str
    wrong: list[tuple[Any, str]] = field(default_factory=list)
    kind: str = "one"                       # one, many, number, qc, ds, grid
    how: str = "Worked out exactly, then checked by a second method."
    show: Callable[[Any], str] = c          # a value as a choice
    ok: Callable[[Any], bool] | None = None  # which wrong values are believable
    figure: dict[str, Any] | None = None
    options: list[tuple[Any, bool, str]] = field(default_factory=list)  # many: (value, right?, why)
    response: dict[str, Any] = field(default_factory=dict)
    accept: list[str] = field(default_factory=list)
    tolerance: str | int = 0
    level: int | None = None                # when some numbers make it harder
    shuffle: bool = False                   # choices that are not in number order
    keep: bool = False                      # choices in the order given


@dataclass(frozen=True)
class Template:
    id: str
    exam: str
    type: str
    subtype: str | None
    difficulty: int
    skills: tuple[str, ...]
    make: Callable[[Random], Q | None]

    @property
    def family(self) -> str:
        return f"t:{self.id}"

    @property
    def section(self) -> str:
        return self.type.split(".")[0]


TEMPLATES: dict[str, Template] = {}


def template(exam: str, topic: str, difficulty: int, *skills: str) -> Callable[[Callable[[Random], Q | None]], Callable[[Random], Q | None]]:
    """`topic` is type.subtype. The id is <exam>-<function name>, and never changes once shipped: it is the family."""
    def add(fn: Callable[[Random], Q | None]) -> Callable[[Random], Q | None]:
        tid = f"{exam}-{fn.__name__.strip('_').replace('_', '-')}"
        if tid in TEMPLATES:
            raise ValueError(f"two templates are called {tid}")
        kind, sub = topic.rsplit(".", 1) if topic.count(".") > 1 else (topic, None)  # a topic may have no sub-topics
        TEMPLATES[tid] = Template(tid, exam, kind, sub, difficulty, skills, fn)
        return fn
    return add


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, F)) and not isinstance(x, bool)


def _pick(r: Random, q: Q, count: int) -> tuple[list[tuple[Any, str | None]], int] | None:
    """The choices in order, the key among them with None for a reason, and where it is."""
    pool: dict[Any, str] = {}
    texts = {_norm(q.show(q.key))}  # the checker's own idea of "the same choice"
    for v, why in q.wrong:
        if v is None or v == q.key or (_is_number(v) and _is_number(q.key) and ((q.key > 0 and v <= 0) or F(v).denominator > 60)):
            continue
        try:
            text = q.show(v)
        except ValueError:  # it would have to be rounded
            continue
        if (q.ok and not q.ok(v)) or _norm(text) in texts:
            continue
        texts.add(_norm(text))
        pool[v] = why
    if len(pool) < count - 1:
        return None
    if _is_number(q.key) and F(q.key).denominator == 1:  # a lone fraction among whole numbers looks wrong at a glance
        whole = {v: why for v, why in pool.items() if F(v).denominator == 1}
        pool = whole if len(whole) >= count else pool
    if not _is_number(q.key) or q.shuffle or q.keep:
        chosen = r.sample(list(pool.items()), count - 1) if not q.keep else list(pool.items())[: count - 1]
        if q.keep:
            rows = [(v, pool.get(v)) for v in [w[0] for w in q.wrong] if v == q.key or v in dict(chosen)]
        else:
            rows = [*chosen, (q.key, None)]
            r.shuffle(rows)
        return rows, next(i for i, (v, _) in enumerate(rows) if v == q.key)
    # Numbers go in order, as on the test. Aim for a place first, so no letter is a favourite.
    low, high = [v for v in pool if v < q.key], [v for v in pool if v > q.key]
    want = r.randrange(count)
    ways = [down for down in (False, True) if (want if not down else count - 1 - want) <= len(low) and (count - 1 - want if not down else want) <= len(high)]
    if not ways:
        return None
    down = ways[0]
    below = want if not down else count - 1 - want
    vals = sorted([*r.sample(low, below), *r.sample(high, count - 1 - below), q.key], reverse=down)
    return [(v, pool.get(v)) for v in vals], vals.index(q.key)


def rounded(x: F) -> list[str]:
    """What a grid-in box takes for an answer that does not end: cut or rounded to fill the box."""
    if any((x * 10**i).denominator == 1 for i in range(5)):
        return []
    out = []
    for p in (3, 4):
        cut = int(abs(x) * 10**p)
        up = int(abs(x) * 10**p + F(1, 2))
        out += [("-" if x < 0 else "") + dec(F(k, 10**p), p).replace(",", "") for k in (cut, up)]
    return list(dict.fromkeys(out))


def _plain(x: Any) -> str:
    x = F(x)
    return str(x.numerator) if x.denominator == 1 else dec(x).replace(",", "") if any((x * 10**i).denominator == 1 for i in range(4)) else f"{x.numerator}/{x.denominator}"


def build(t: Template, seed: int, origin: str = "generated") -> dict[str, Any] | None:
    """One finished item (docs/ITEMS.md), or None when these numbers make a poor question. The same seed gives the same item."""
    r = Random(f"{t.id}:{seed}")
    q = t.make(r)
    if q is None:
        return None
    if q.key != q.check:
        raise KeyMismatch(f"{t.id} seed {seed}: {q.key!r} by one method, {q.check!r} by the other\n{q.stem}")
    response: dict[str, Any] = {"kind": q.kind if q.kind not in ("qc", "ds") else "one", **q.response}
    choices, per, key = None, {}, q.key
    if q.kind in ("qc", "ds"):
        texts = QC if q.kind == "qc" else DS
        choices = [{"id": "ABCDE"[i], "text": x} for i, x in enumerate(texts)]
        per = {k: why for k, why in q.wrong if k != q.key}
    elif q.kind == "one":
        got = _pick(r, q, OPTIONS[t.exam])
        if got is None:
            return None
        rows, at = got
        choices = [{"id": "ABCDE"[i], "text": q.show(v)} for i, (v, _) in enumerate(rows)]
        key, per = "ABCDE"[at], {"ABCDE"[i]: why for i, (_, why) in enumerate(rows) if why}
    elif q.kind == "many":
        right = [v for v, good, _ in q.options if good]
        if right != q.key or not right:
            raise KeyMismatch(f"{t.id} seed {seed}: marked {right}, worked out {q.key}")
        if len({q.show(v) for v, _, _ in q.options}) != len(q.options):
            return None
        choices = [{"id": "ABCDEFGHI"[i], "text": q.show(v)} for i, (v, _, _) in enumerate(q.options)]
        key = [x["id"] for x, (_, good, _) in zip(choices, q.options) if good]
        per = {x["id"]: why for x, (_, _, why) in zip(choices, q.options) if why}
    elif q.kind == "number":
        key = {"value": _plain(q.key), "accept": q.accept or (rounded(F(q.key)) if t.exam in ("sat", "act") else [])}
        if q.tolerance:
            key["tolerance"] = q.tolerance
    elif q.kind == "grid":
        choices = q.response["columns"]
        response = {"kind": "grid", "slots": q.response["slots"]}
    item = {
        "exam": t.exam, "section": t.section, "type": t.type, "subtype": t.subtype, "skills": list(t.skills),
        "difficulty": q.level or t.difficulty, "difficulty_basis": "guess", "response": response, "stem": q.stem, "key": key,
        "explanation": {"key_step": q.step, "trap": q.trap, "full": q.full, **({"per_choice": per} if per else {})},
        "source": {"name": brand.NAME, "licence": LICENCE, "origin": origin},
        "key_origin": {"method": "computed", "detail": q.how},
        "family": t.family, "variant": str(seed),
    }
    if choices:
        item["choices"] = choices
    if q.figure:
        item["figure"] = q.figure
    item["id"] = f"{t.id}-{digest(item, q.show(q.key) if q.kind == 'one' else str(q.key))}"
    return item


def digest(item: dict[str, Any], key: str) -> str:
    """Eight letters from the numbers in the question and its answer, in any order. The same numbers with other names, wording or
    wrong answers get the same id, so nobody meets a variant twice."""
    text = item["stem"] + json.dumps(item.get("figure"), sort_keys=True)
    seen = sorted(re.findall(r"\d+(?:\.\d+)?", text.replace("{,}", "").replace(",", ""))) + [key]
    if len(seen) < 3:  # no numbers to speak of: the words are the variant
        seen += [text, *sorted(x["text"] for x in item.get("choices") or [])]
    return hashlib.sha256("|".join(seen).encode()).hexdigest()[:8]


def qc(given: str, a: str, b: str) -> str:
    """The stem of a Quantitative Comparison."""
    return (f"{given}\n\n" if given else "") + f"| Quantity A | Quantity B |\n|:---:|:---:|\n| {a} | {b} |"


def ds(question: str, one: str, two_: str) -> str:
    return f"{question}\n\n(1) {one}\n\n(2) {two_}"
