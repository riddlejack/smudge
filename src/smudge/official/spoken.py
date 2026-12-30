"""Maths written out for a screen reader, back to TeX: "one half of h squared" -> \\frac{1}{2}h^{2}.

ETS prints each formula as a picture with these words beside it. When a phrase is outside this small grammar, tex() gives None and the picture is used.
"""
from __future__ import annotations

import re

NUMBERS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen".split())}
PARTS = {"half": 2, "halves": 2, "third": 3, "fourth": 4, "quarter": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
RELATIONS = {("is", "less", "than"): "<", ("is", "greater", "than"): ">", ("which", "is", "less", "than"): "<", ("equals",): "=", ("=",): "="}


class _No(Exception):
    pass


class _Reader:
    def __init__(self, text: str):
        text = re.sub(r"(?<=\d),(?=\d{3})", "THOUSAND", text.replace("\u00a0", " "))
        self.t = re.findall(r"\d+THOUSAND\d+|\d+(?:\.\d+)?[A-Za-z]*|[A-Za-z]+|[=+]", text)
        if re.sub(r"[\s,.]|THOUSAND", "", text) != re.sub(r"THOUSAND", "", "".join(self.t)).replace(".", ""):
            raise _No
        self.i = 0

    def at(self, *want: str) -> bool:
        return tuple(x.lower() for x in self.t[self.i:self.i + len(want)]) == want

    def eat(self, *want: str) -> bool:
        if self.at(*want):
            self.i += len(want)
            return True
        return False

    def need(self, *want: str) -> None:
        if not self.eat(*want):
            raise _No

    def line(self) -> str:
        out = self.sum()
        while self.i < len(self.t):
            for words, sign in RELATIONS.items():
                if self.eat(*words):
                    out += f" {sign} " + self.sum()
                    break
            else:
                raise _No
        return out

    def sum(self) -> str:
        out = self.term()
        while True:
            if self.eat("+"):
                out += " + " + self.term()
            elif self.eat("minus"):
                out += " - " + self.term()
            else:
                return out

    def term(self) -> str:
        out = self.factor()
        while self.i < len(self.t):
            if self.eat("times"):
                out += r" \times " + self.factor()
            elif self.eat("comma"):
                out = f"({out}, {self.sum()})"
            elif self.eat("percent"):
                out += r"\%"
            elif self.at("and") and self.mixed(1):
                self.i += 1
                out += self.factor()
            elif re.fullmatch(r"[a-zA-Z]|\d+[a-z]", self.t[self.i]):
                out += self.factor()
            else:
                return out
        return out

    def mixed(self, ahead: int) -> bool:
        nxt = self.t[self.i + ahead:self.i + ahead + 2]
        return len(nxt) == 2 and self.count(nxt[0]) is not None and self.part(nxt[1]) is not None

    @staticmethod
    def count(w: str) -> str | None:
        return w if w.isdigit() else NUMBERS.get(w.lower())

    @staticmethod
    def part(w: str) -> int | None:
        return PARTS.get(w.lower()) or PARTS.get(w.lower().removesuffix("s"))

    def factor(self) -> str:
        out = self.atom()
        while True:
            if self.eat("squared"):
                out += "^{2}"
            elif self.eat("cubed"):
                out += "^{3}"
            elif self.eat("raised", "to", "the", "power"):
                out += "^{" + self.factor() + "}"
            elif self.eat("raised", "to", "the"):
                out += "^{" + self.sum() + "}"
                self.need("power")
            else:
                return out

    def atom(self) -> str:
        if self.i >= len(self.t):
            raise _No
        if self.eat("negative"):
            return "-" + self.factor()
        if self.eat("open", "parenthesis"):
            inside = self.sum()
            self.need("close", "parenthesis")
            return f"({inside})"
        if self.eat("the", "sum", "of", "the", "two", "fractions"):
            a = self.factor_over()
            self.need("and")
            return f"{a} + {self.factor_over()}"
        if self.eat("the", "fraction", "with", "numerator"):
            top = self.sum()
            self.need("and", "denominator")
            return r"\frac{" + top + "}{" + self.sum() + "}"
        if self.eat("the", "fraction"):
            return self.factor_over()
        if self.eat("the", "absolute", "value", "of"):
            return f"|{self.sum()}|"
        if self.eat("the", "cube", "root", "of"):
            return r"\sqrt[3]{" + self.factor() + "}"
        if self.eat("the", "positive", "square", "root", "of"):
            return r"\sqrt{" + self.factor() + "}"
        if self.mixed(0):
            out = r"\frac{" + str(self.count(self.t[self.i])) + "}{" + str(self.part(self.t[self.i + 1])) + "}"
            self.i += 2
            return out + self.factor() if self.eat("of") else out
        w = self.t[self.i]
        n = self.count(w)
        if n is None and re.fullmatch(r"[a-zA-Z]{1,2}|\d+[a-z]", w):
            n = w
        if n is None and "THOUSAND" in w:
            n = w.replace("THOUSAND", "{,}")
        if n is None:
            raise _No
        self.i += 1
        if len(w) == 1 and w.isalpha() and self.at("of"):           # f of x
            self.i += 1
            return f"{w}({self.atom()})"
        if self.eat("over"):
            return r"\frac{" + n + "}{" + self.factor() + "}"
        return n

    def factor_over(self) -> str:
        """Always an 'a over b'."""
        out = self.factor()
        if not out.startswith(r"\frac"):
            raise _No
        return out


def tex(words: str) -> str | None:
    try:
        r = _Reader(words)
        out = r.line()
        return out if r.i == len(r.t) else None
    except (_No, RecursionError):
        return None


def number(words: str) -> str | None:
    """'fourteen over five' -> '14/5', '1 over 4' -> '1/4', '3,600' -> '3600'."""
    m = re.fullmatch(r"(-?)\$?([\d,]+(?:\.\d+)?)%?", words.strip())
    if m:
        return m[1] + m[2].replace(",", "")
    t = tex(words)
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", t or "")
    return f"{m[1]}{m[2]}/{m[3]}" if m else t if t and re.fullmatch(r"-?\d+(\.\d+)?", t) else None
