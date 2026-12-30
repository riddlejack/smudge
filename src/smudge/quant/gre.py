"""GRE Quantitative Reasoning templates: arithmetic, algebra, word problems. Geometry and data are in gre_more.py."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import product
from math import factorial, gcd, lcm

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, ordinal, pct, people, plural, poly, pw, qc, relate, template, two, usd

gre = partial(template, "gre")
ARITH, ALG, WORD = "quant.arithmetic", "quant.algebra", "quant.word_problems"


# ---- arithmetic ----
@gre(f"{ARITH}.percents", 2, "percent change on a changed amount")
def successive_percent(r):
    up, down = r.choice([10, 20, 25, 30, 40, 50, 60]), r.choice([10, 15, 20, 25, 30, 40])
    key = F((100 + up) * (100 - down), 100)
    price = F(200)
    price += price * F(up, 100)
    price -= price * F(down, 100)
    thing, first, then = r.choice([("a museum's yearly attendance", "rose", "fell"), ("the price of a used car", "went up", "came down"),
                                   ("a town's water use", "rose", "fell"), ("the rent on a studio", "went up", "was cut")])
    return Q(f"Last year {thing} {first} by {up} percent. This year it {then} by {down} percent. The current figure is what percent of the figure before both changes?",
             key, price / 200 * 100, show=pct,
             wrong=[(F(100 + up - down), "Adds the two percents, but the second one is taken of a different amount."), (F((100 - up) * (100 + down), 100), "Turns the rise into a fall and the fall into a rise."),
                    (F(100 + up), "Stops after the rise."), (F(100 - down), "Uses only the fall."), (key - 100 if key > 100 else 100 - key, "Gives the size of the change, not the percent of the original."),
                    (F(100 - up + down), "Subtracts the rise and adds the fall."), (F((100 + up) * (100 + down), 100), "Treats the fall as another rise."), (F(up + down), "Adds the two percents.")],
             step=f"Multiply the two factors: ${dec(F(100 + up, 100))} \\times {dec(F(100 - down, 100))}$.",
             trap=f"A {down} percent fall is {down} percent of the raised figure, not of the original.",
             full=f"Call the original 100. After the {up} percent rise it is {100 + up}. The fall then takes {down} percent of {100 + up}, which is {dec(F((100 + up) * down, 100))}. That leaves {dec(key)}, so the current figure is {pct(key)} of the original.",
             how="Multiplied the factors, then checked by following an amount of 200 through both changes.")


@gre(f"{ARITH}.percents", 2, "work back from the amount after a percent")
def before_the_discount(r):
    off, orig = r.choice([15, 20, 30, 35, 40, 45]), r.randrange(40, 400, 20)
    now = F(orig * (100 - off), 100)
    who, she, her = people(r)[0]
    thing = r.choice(["a jacket", "a desk lamp", "a pair of boots", "a suitcase"])
    return Q(f"{who} paid {usd(now)} for {thing} after a discount of {off} percent. What was the price, in dollars, before the discount?", orig,
             only(p for p in range(1, 1200) if F(p) - F(p * off, 100) == now), kind="number", response={"before": "$"},
             step=f"{usd(now)} is {100 - off} percent of the old price, so divide by {dec(F(100 - off, 100))}.",
             trap=f"Adding {off} percent back to {usd(now)} is wrong: the {off} percent was taken of the larger, older price.",
             full=f"Let the old price be $p$. Then ${dec(F(100 - off, 100))}p = {dec(now)}$, so $p = {orig}$. Check: {off} percent of {usd(orig)} is {usd(F(orig * off, 100))}, and {usd(orig)} less that is {usd(now)}.",
             how="Divided by the share left, then checked by trying every whole-dollar price.")


@gre(f"{ARITH}.divisibility", 3, "write a number from its remainder")
def remainder_of_a_multiple(r):
    d = r.choice([7, 8, 9, 11, 12, 13])
    rem, k, b = r.randrange(2, d), r.randrange(2, 7), r.randrange(1, 10)
    key = (k * rem + b) % d
    if key == rem or key == 0:
        return None
    seen = {(k * n + b) % d for n in range(rem, 60 * d, d)}
    return Q(f"When the positive integer $n$ is divided by {d}, the remainder is {rem}. What is the remainder when ${lin(k, b, 'n')}$ is divided by {d}?", key, only(seen),
             ok=lambda v: 0 <= v < d,
             wrong=[(rem, "Assumes the remainder does not change."), ((k * rem) % d, f"Forgets to add {b}."), ((rem + b) % d, f"Forgets to multiply by {k}."), (b % d, f"Keeps only the {b}."),
                    ((k * rem - b) % d, f"Subtracts {b} instead of adding it."), ((k + rem + b) % d, "Adds where it should multiply."), ((k * (rem + b)) % d, f"Adds {b} before multiplying."),
                    (d - key, "Counts how far the number is below the next multiple."), (k, "Repeats the multiplier.")],
             step=f"Try the smallest such number, $n = {rem}$: then ${lin(k, b, 'n')} = {k * rem + b}$.",
             trap=f"Do not stop at {k * rem + b}. A remainder must be less than {d}." if k * rem + b >= d else "The multiple of the divisor in $n$ stays a multiple after you scale it, so only the remainder matters.",
             full=f"Write $n = {d}q + {rem}$. Then ${lin(k, b, 'n')} = {d * k}q + {k * rem + b}$. The first part is a multiple of {d}, so only {k * rem + b} matters, and {k * rem + b} divided by {d} leaves {key}.",
             how="Used the general form, then checked 60 values of n.")


@gre(f"{ARITH}.exponents", 3, "find the cycle of units digits")
def units_digit(r):
    a, b = r.choice([2, 3, 7, 8]), r.choice([2, 3, 7, 8, 4, 9])
    e, f_ = r.randrange(21, 90), r.randrange(21, 90)
    if a == b:
        return None
    def cyc(x):
        out = [x % 10]
        while out[-1] * x % 10 != out[0]:
            out.append(out[-1] * x % 10)
        return out
    ca, cb = cyc(a), cyc(b)
    ua, ub = ca[(e - 1) % len(ca)], cb[(f_ - 1) % len(cb)]
    big = pow(a, e) + pow(b, f_)
    key = (ua + ub) % 10
    return Q(f"What is the units digit of ${pw(a, e)} + {pw(b, f_)}$?", key, big % 10, ok=lambda v: 0 <= v < 10,
             wrong=[(ua, f"The units digit of ${pw(a, e)}$ alone."), (ub, f"The units digit of ${pw(b, f_)}$ alone."), (ua * ub % 10, "Multiplies the units digits instead of adding them."),
                    ((a + b) % 10, "Adds the bases and ignores the powers."), ((ca[e % len(ca)] + ub) % 10, f"One step too far along the cycle for {a}."), ((ua + cb[f_ % len(cb)]) % 10, f"One step too far along the cycle for {b}."),
                    ((a * e + b * f_) % 10, "Multiplies each base by its power."), (pow(a + b, e, 10), "Adds the bases first.")],
             step=f"Units digits of powers repeat. For {a} the cycle is {', '.join(map(str, ca))}; for {b} it is {', '.join(map(str, cb))}.",
             trap="When the power divides evenly by the length of the cycle, you want the last digit in the cycle, not the first.",
             full=f"{e} divided by {len(ca)} leaves {e % len(ca)}, so ${pw(a, e)}$ ends in {ua}. {f_} divided by {len(cb)} leaves {f_ % len(cb)}, so ${pw(b, f_)}$ ends in {ub}. The sum ends in the same digit as ${ua} + {ub} = {ua + ub}$, which is {key}.",
             how="Read off the cycles, then checked by computing the full number.")


@gre(f"{ARITH}.divisibility", 2, "least common multiple in context")
def flashing_together(r):
    a, b = r.choice([(12, 18), (15, 20), (18, 24), (16, 24), (20, 24), (10, 12), (14, 21), (20, 30), (24, 36), (9, 12), (15, 18), (8, 20)])
    mins = r.choice([6, 9, 12, 15, 18, 24, 30])
    every = lcm(a, b)
    if mins * 60 % every:
        return None
    key = mins * 60 // every
    count = sum(1 for t in range(1, mins * 60 + 1) if t % a == 0 and t % b == 0)
    x, verb = r.choice([("Two warning lights", "flash"), ("Two harbor buoys", "blink"), ("Two church bells", "ring")])
    return Q(f"{x} {verb} at the same moment. After that, one {verb}{'es' if verb == 'flash' else 's'} every {a} seconds and the other every {b} seconds. In the {mins} minutes that follow, how many more times will they {verb} at the same moment?",
             key, count, ok=lambda v: F(v).denominator == 1,
             wrong=[(F(mins * 60, a * b), f"Uses the product {a * b} in place of the least common multiple."), (key + 1, "Counts the moment at the start, which the question leaves out."), (key - 1, "Drops the last one, which falls exactly at the end."),
                    (F(mins * 60, gcd(a, b)), "Uses the greatest common factor."), (F(mins * 60, a), "Counts one of them on its own."), (F(mins * 60, b), "Counts the other one on its own."), (F(mins * 60, a + b), "Adds the two intervals."),
                    (F(mins * 60, a) + F(mins * 60, b), "Counts every time either one goes."), (every, "Gives the gap in seconds, not the count."), (key * 2, "Counts each shared moment twice.")],
             step=f"They meet every lcm({a}, {b}) = {every} seconds.", trap=f"The product, {a * b}, is a common multiple but not the least one, because {a} and {b} share a factor.",
             full=f"The least common multiple of {a} and {b} is {every}. There are {mins * 60} seconds in {mins} minutes, and {mins * 60} ÷ {every} = {key}. The starting moment is not counted.",
             how="Used the least common multiple, then checked by stepping through every second.")


@gre(f"{ARITH}.divisibility", 3, "count prime factors in a factorial")
def primes_in_a_factorial(r):
    p, n = r.choice([2, 3, 5]), r.randrange(14, 41)
    parts, q = [], p
    while q <= n:
        parts.append(n // q)
        q *= p
    key, left, slow = sum(parts), factorial(n), 0
    while left % p == 0:
        left, slow = left // p, slow + 1
    if len(parts) < 2:
        return None
    return Q(f"If ${pw(p, 'k')}$ is a factor of {n}!, what is the greatest possible integer value of $k$?\n\n(Note: {n}! is the product of all the integers from 1 to {n}.)", key, slow,
             wrong=[(parts[0], f"Counts the multiples of {p} once each and misses the extra factors in {p * p} and its multiples."), (key - 1, "One factor short."), (key + 1, "One factor too many."),
                    (parts[0] + 1, f"Counts the multiples of {p}, plus one."), (n - parts[0], f"Counts the numbers that are not multiples of {p}."), (F(n, p) * 2 if n % p == 0 else parts[0] * 2, "Doubles the count of multiples."),
                    (sum(parts[1:]), "Counts only the extra factors."), (n, "Uses the number itself."), (key + 2, "Counts the higher powers twice.")],
             step=f"Count multiples of {p}, then of {p * p}{', and so on' if len(parts) > 2 else ''}: {' + '.join(map(str, parts))}.",
             trap=f"{p * p} holds two factors of {p}. Counting each multiple of {p} once gives only {parts[0]}.",
             full=f"Up to {n} there are {parts[0]} multiples of {p}. " + " ".join(f"Multiples of {p ** (i + 2)} add {k} more." for i, k in enumerate(parts[1:])) + f" The total is {key}.",
             how="Counted the multiples, then checked by dividing the real factorial.")


@gre(f"{ARITH}.fractions", 2, "take a fraction of what is left")
def fraction_of_the_rest(r):
    a, b = r.choice([F(1, 3), F(1, 4), F(2, 5), F(1, 5), F(3, 8), F(1, 6)]), r.choice([F(1, 2), F(1, 3), F(2, 3), F(1, 4), F(3, 4), F(2, 5)])
    if a == b:
        return None
    who, she, her = people(r)[0]
    whole = 720
    left = whole - whole * a
    left -= left * b
    key = (1 - a) * (1 - b)
    s1, s2, noun = r.choice([("rent", "food", "pay"), ("tools", "seed", "budget"), ("printing", "postage", "grant")])
    return Q(f"{who} spent {m(a)} of {her} {noun} on {s1} and then {m(b)} of what was left on {s2}. What fraction of {her} {noun} remained?", key, F(left, whole),
             wrong=[(1 - a - b, f"Takes {m(b)} of the whole {noun}, not of what was left."), (a * b, "Multiplies the two shares that were spent."), ((1 - a) * b, f"The share spent on {s2}."), (a + b, "Adds the two fractions."),
                    (1 - a * b, "Subtracts the product from 1."), (1 - a, f"Stops after {s1}."), (a + (1 - a) * b, "The share spent, not the share left."), (1 - b, f"Leaves out {s1}.")],
             step=f"Keep what is left each time: ${num(1 - a)} \\times {num(1 - b)}$.", trap=f"The {m(b)} is of what was left, not of the whole {noun}.",
             full=f"After {s1}, {m(1 - a)} is left. Of that, {m(b)} goes to {s2}, so {m(1 - b)} of it stays: ${num(1 - a)} \\times {num(1 - b)} = {num(key)}$.",
             how="Multiplied the shares left, then checked by spending 720 step by step.")


@gre(f"{ARITH}.exponents", 3, "add equal powers")
def equal_powers(r):
    b, n = r.choice([3, 4, 5]), r.randrange(8, 31)
    k = r.choice([b - 1, b, b + 1, b])
    key = "A" if k > b else "B" if k < b else "C"
    terms = " + ".join([pw(b, n)] * k)
    return Q(qc("", m(terms), m(pw(b, n + 1))), key, relate([(k * b**n, b ** (n + 1))]), kind="qc",
             wrong=[("A", f"There are {k} equal terms, and ${pw(b, n + 1)}$ is {b} of them."), ("B", f"There are {k} equal terms, and ${pw(b, n + 1)}$ is {b} of them."),
                    ("C", f"They would be equal with exactly {b} terms. Here there are {k}."), ("D", "Both quantities are fixed numbers, so one relationship always holds.")],
             step=f"Quantity A is ${k} \\times {pw(b, n)}$ and Quantity B is ${b} \\times {pw(b, n)}$.", trap=f"Adding equal powers does not add the exponents. ${terms}$ is ${k} \\times {pw(b, n)}$, not ${pw(b, k * n)}$.",
             full=f"Factor out ${pw(b, n)}$. Quantity A has {k} of them. Quantity B is ${pw(b, n + 1)} = {b} \\times {pw(b, n)}$, so it has {b}. " + ("The two are equal." if k == b else f"{max(k, b)} is more than {min(k, b)}, so Quantity {key} is greater."),
             how="Factored, then checked by computing both numbers in full.")


@gre(f"{ARITH}.number_properties", 3, "odd and even rules")
def must_be_odd(r):
    want = r.choice(["odd", "even"])
    pa, pb = r.choice([(1, 0), (0, 1), (1, 1)])
    x, y = r.choice([("a", "b"), ("m", "n"), ("p", "q")])
    bank = [(f"{x}{y} + {x}", lambda a, b: a * b + a), (f"{x}^2 + {y}", lambda a, b: a * a + b), (f"{x}({y} + 1)", lambda a, b: a * (b + 1)), (f"2{x} + {y}", lambda a, b: 2 * a + b), (f"({x} + {y})^2", lambda a, b: (a + b) ** 2),
            (f"3{x} + 2{y}", lambda a, b: 3 * a + 2 * b), (f"{x}^2{y}^2", lambda a, b: a * a * b * b), (f"{x} - {y} + 1", lambda a, b: a - b + 1), (f"3{x}{y}", lambda a, b: 3 * a * b), (f"{x}^2 - {y}^2", lambda a, b: a * a - b * b)]
    picked = r.sample(bank, 5)
    goal = 1 if want == "odd" else 0
    rows, brute = [], []
    for text, f in picked:
        got = f(pa, pb) % 2
        rows.append((text, got == goal, f"With ${x}$ {'odd' if pa else 'even'} and ${y}$ {'odd' if pb else 'even'}, this is {'odd' if got else 'even'}."))
        if all(f(a, b) % 2 == goal for a, b in product(range(-7, 9), repeat=2) if a % 2 == pa and b % 2 == pb):
            brute.append(text)
    if not 1 < len(brute) < 5:
        return None
    s = "both odd" if pa and pb else None
    return Q((f"The integers ${x}$ and ${y}$ are {s}." if s else f"${x}$ is an {'odd' if pa else 'even'} integer and ${y}$ is an {'odd' if pb else 'even'} integer.") + f" Which of the following must be {want}?\n\nIndicate all such expressions.",
             [t for t, good, _ in rows if good], brute, kind="many", options=rows, show=m,
             step=f"Put in one easy pair, ${x} = {pa or 2}$ and ${y} = {pb or 2}$. Only odd or even matters.", trap="Any product with one even factor is even, however many odd factors it has.",
             full="Test each expression with one pair of the right kind: " + "; ".join(f"${t}$ is {'odd' if f(pa or 2, pb or 2) % 2 else 'even'}" for t, f in picked) + ". One test settles it, because odd or even depends only on whether each integer is odd or even.",
             how="Used the odd and even rules, then checked every pair of integers from -7 to 8.")


@gre(f"{ARITH}.fractions", 3, "repeating decimals")
def digit_far_out(r):
    d = r.choice([7, 7, 13, 27, 37, 41])
    k, at = r.randrange(1, d), r.randrange(40, 200)
    if gcd(k, d) > 1:
        return None
    rep, rest = "", k
    while True:
        rep, rest = rep + str(rest * 10 // d), rest * 10 % d
        if rest == k:
            break
    i = (at - 1) % len(rep)
    return Q(f"In the decimal form of {m(F(k, d))}, what is the {ordinal(at)} digit to the right of the decimal point?", int(rep[i]), 10**at * k // d % 10, ok=lambda v: 0 <= v < 10,
             wrong=[*[(int(x), "This digit is in the repeating block, at another place.") for x in dict.fromkeys(rep)], (at % len(rep), "Gives the remainder, not the digit it points to."), *[(x, "This digit never appears in the repeating block.") for x in range(10) if str(x) not in rep]],
             step=f"The digits repeat in blocks of {len(rep)}: {rep}.", trap="The remainder tells you the place in the block. A remainder of 0 means the last place.",
             full=f"Long division gives {m(F(k, d))} $= 0.\\overline{{{rep}}}$. Dividing {at} by {len(rep)} leaves {at % len(rep)}, so the {ordinal(at)} digit is the {'last' if at % len(rep) == 0 else ordinal(at % len(rep))} one in the block, {rep[i]}.",
             how="Used the repeating block, then checked by computing that many digits.")


@gre(f"{ARITH}.number_properties", 2, "count integers in a range")
def multiples_in_range(r):
    a, b = r.randrange(100, 400), r.randrange(500, 1000)
    p, q = r.choice([(4, 6), (6, 9), (3, 4), (6, 8), (4, 10), (6, 10), (5, 7), (8, 12)])
    k = lcm(p, q)
    return Q(f"How many integers from {a} to {b}, inclusive, are multiples of both {p} and {q}?", b // k - (a - 1) // k, sum(1 for n in range(a, b + 1) if n % p == 0 and n % q == 0), kind="number",
             step=f"A multiple of both {p} and {q} is a multiple of {k}.", trap=f"Count the ends with care: the first is {-(-a // k) * k} and the last is {b // k * k}. Subtracting and dividing gives the gaps, one fewer than the numbers.",
             full=f"The least common multiple of {p} and {q} is {k}. The first multiple in the range is {-(-a // k)} × {k} = {-(-a // k) * k} and the last is {b // k} × {k} = {b // k * k}. That is {b // k} − {-(-a // k)} + 1 = {b // k - (a - 1) // k} numbers.",
             how="Counted by the least common multiple, then checked every integer in the range.")


@gre(f"{ARITH}.number_properties", 3, "powers of fractions and negatives")
def powers_and_size(r):
    p, q = r.choice([(2, 3), (3, 4), (2, 4), (3, 5), (2, 5), (4, 5), (1, 2), (1, 3)])
    if r.random() < .5:
        p, q = q, p
    given, xs = r.choice([("0 < x < 1", [F(i, 10) for i in range(1, 10)]), ("x > 1", [F(i, 4) for i in range(5, 30)]), ("-1 < x < 0", [F(-i, 10) for i in range(1, 10)]), ("x < -1", [F(-i, 4) for i in range(5, 30)]), ("x < 0", [F(-i, 4) for i in range(1, 30) if i != 4]), ("x > 0", [F(i, 4) for i in range(1, 30) if i != 4])])
    def sign(t):  # the sign of x^p - x^q = x^low (±)(x^gap - 1), read off for one region
        lo, hi = min(p, q), max(p, q)
        s = {"in+": 1, "out+": 1, "in-": (-1) ** lo, "out-": (-1) ** lo}[t]
        up = {"in+": -1, "out+": 1, "in-": -1, "out-": 1 if (hi - lo) % 2 == 0 else -1}[t]
        return s * up * (1 if p > q else -1)
    regions = {"0 < x < 1": ["in+"], "x > 1": ["out+"], "-1 < x < 0": ["in-"], "x < -1": ["out-"], "x < 0": ["in-", "out-"], "x > 0": ["in+", "out+"]}[given]
    signs = {sign(t) for t in regions}
    key = "D" if len(signs) > 1 else "A" if signs == {1} else "B"
    P, X = (lambda e: "x" if e == 1 else pw("x", e)), [xs[1], xs[-2]]
    show = [f"$x = {num(v)}$ gives ${num(v ** p)}$ and ${num(v ** q)}$" for v in X]
    return Q(qc(m(given), m(P(p)), m(P(q))), key, relate((x**p, x**q) for x in xs), kind="qc",
             wrong=[("A", f"Try $x = {num(X[0])}$ and see which is larger."), ("B", f"Try $x = {num(X[0])}$ and see which is larger."), ("C", "They are equal only at $-1$, $0$ or $1$, and the condition rules those out." if "0 < x < 1" in given else "The powers differ, so the values differ for almost every $x$."),
                    ("D", "Every $x$ that fits the condition gives the same order. Two very different values are enough to see it.")],
             step="Test one value near 0 and one far from it, inside the condition given.", trap="A higher power is not always larger. It is smaller between 0 and 1, and its sign flips with odd powers of a negative number.",
             full=f"Try two values: {show[0]}; {show[1]}. " + ("The order changes, so no single relationship holds." if key == "D" else f"Quantity {key} is greater both times, and the rule for powers in this range says it always will be."),
             how="Used the sign rules for powers, then checked values across the range.")


# ---- algebra ----
@gre("quant.arithmetic.absolute_value", 2, "absolute value as a distance")
def distance_from_a_point(r):
    a, k, b = r.randrange(-6, 9), r.choice([1, 2, 3]), r.randrange(4, 15)
    if a == 0 or b % k == 0 and r.random() < .5:
        return None
    lo, hi = F(a * k - b, k), F(a * k + b, k)
    inside = "<" if r.random() < .6 else ">"
    edge = int(hi) if hi.denominator == 1 else int(hi) + 1
    low = int(lo) if lo.denominator == 1 else -int(-lo // 1) - (1 if lo < 0 else 0)
    vals = sorted({low - 1, low, low + 1, 0, a, edge - 1, edge, -a})
    vals = sorted(r.sample(vals, 6)) if len(vals) > 6 else vals
    good = [v for v in vals if (lo < v < hi) == (inside == "<") and v not in (lo, hi)]
    if not 2 <= len(good) < len(vals):
        return None
    side = (lambda v: abs(k * v - k * a) < b) if inside == "<" else (lambda v: abs(k * v - k * a) > b)
    e = lin(k, -k * a)
    return Q(f"If $|{e}| {inside} {b}$, which of the following could be the value of $x$?\n\nIndicate all such values.", good, [v for v in vals if side(v)], kind="many", show=m,
             options=[(v, v in good, f"$|{num(k * v - k * a)}| = {abs(k * v - k * a)}$, which is {'less than' if abs(k * v - k * a) < b else 'more than' if abs(k * v - k * a) > b else 'exactly'} {b}.") for v in vals],
             step=f"Split it: ${num(-b)} < {e} < {b}$." if inside == "<" else f"Split it: ${e} > {b}$ or ${e} < {num(-b)}$.", trap="An absolute value gives two boundaries, one on each side. Solving only the positive case loses half the answer.",
             full=(f"${num(-b)} < {e} < {b}$ gives ${num(lo)} < x < {num(hi)}$." if inside == "<" else f"Either $x > {num(hi)}$ or $x < {num(lo)}$.") + f" The boundary values themselves do not count. From the list that leaves {', '.join(m(v) for v in good)}.",
             how="Solved the inequality, then checked by putting in each value.")


@gre(f"{ALG}.linear_equations", 2, "add equations to get what is asked")
def add_the_equations(r):
    a, b = r.sample(range(2, 10), 2)
    x, y = r.randrange(-6, 13), r.randrange(-6, 13)
    if x == y or x + y == 0:
        return None
    p, q, s = a * x + b * y, b * x + a * y, x + y
    det = a * a - b * b
    X, Y = F(p * a - b * q, det), F(a * q - b * p, det)
    return Q(f"If ${two(a, b)} = {num(p)}$ and ${two(b, a)} = {num(q)}$, what is the value of $x + y$?", F(p + q, a + b), X + Y, ok=lambda v: abs(v) < 400,
             wrong=[(x, "The value of $x$ alone."), (y, "The value of $y$ alone."), (p + q, f"Adds the equations but forgets to divide by {a + b}."), (F(p - q, a - b), "The value of $x - y$."), (-s, "Loses a sign."),
                    (s + 1, "Close, but put it back into the question and it does not work."), (s - 1, "Close, but put it back into the question and it does not work."), (x * y, "The product $xy$."), (F(p + q, 2), "Divides the sum by 2.")] if s > 0 else
                   [(x, "The value of $x$ alone."), (y, "The value of $y$ alone."), (p + q, f"Adds the equations but forgets to divide by {a + b}."), (x - y, "The value of $x - y$."), (-s, "Loses a sign."), (s + 1, "Close, but put it back into the question and it does not work."), (s - 1, "Close, but put it back into the question and it does not work."), (x * y, "The product $xy$.")],
             step=f"Add the equations: ${a + b}x + {a + b}y = {num(p + q)}$.", trap="You can solve for $x$ and $y$ one at a time, but it takes three times as long and the question asks only for the sum.",
             full=f"Adding gives ${a + b}(x + y) = {num(p + q)}$, so $x + y = {num(s)}$. (Solving fully gives $x = {num(X)}$ and $y = {num(Y)}$.)",
             how="Added the equations, then checked by solving for each letter.")


@gre(f"{ALG}.quadratics", 3, "both roots count")
def both_roots(r):
    p, q = r.sample(range(-9, 10), 2)
    if 0 in (p, q) or p + q == 0:
        return None
    lo, hi = min(p, q), max(p, q)
    k = r.choice([lo - r.randrange(1, 4), hi + r.randrange(1, 4), r.randrange(lo, hi + 1), lo, hi])
    if k == 0:
        return None
    roots = [x for x in range(-60, 61) if x * x - (p + q) * x + p * q == 0]
    key = "A" if k < lo else "B" if k > hi else "D"
    return Q(qc(f"${poly([1, -(p + q), p * q])} = 0$", m("x"), m(k)), key, relate((x, k) for x in roots), kind="qc",
             wrong=[("A", f"True for $x = {num(hi)}$, but check $x = {num(lo)}$ as well."), ("B", f"True for $x = {num(lo)}$, but check $x = {num(hi)}$ as well."), ("C", "At most one of the two roots can equal Quantity B."),
                    ("D", "There are two values of $x$, but both fall on the same side of Quantity B.")] if key == "D" else
                   [("A", f"The roots are ${num(lo)}$ and ${num(hi)}$. Compare each with ${num(k)}$."), ("B", f"The roots are ${num(lo)}$ and ${num(hi)}$. Compare each with ${num(k)}$."), ("C", f"${num(k)}$ is not a root."), ("D", "There are two values of $x$, but both fall on the same side of Quantity B.")],
             step=f"Factor: $({lin(1, -lo)})({lin(1, -hi)}) = 0$, so $x = {num(lo)}$ or $x = {num(hi)}$.", trap="Two possible values do not automatically mean the answer is D. Compare both before you decide.",
             full=f"The equation factors to give $x = {num(lo)}$ or $x = {num(hi)}$. Compare each with ${num(k)}$: " + {"A": "both are greater", "B": "both are less", "D": "they do not give the same result"}[key] + f", so {'the relationship cannot be determined' if key == 'D' else f'Quantity {key} is greater'}.",
             how="Factored, then checked by trying every integer from -60 to 60.")


@gre(f"{ALG}.functions", 2, "follow a made-up rule")
def new_symbol(r):
    s = r.choice(["\\diamond", "\\star", "\\oplus"])
    a, k, form = r.randrange(2, 8), r.randrange(-6, 10), r.randrange(3)
    if k in (0, a):
        return None
    text, f = [("x^2 - xy", lambda x, y: x * x - x * y), ("3x - 2y", lambda x, y: 3 * x - 2 * y), ("xy + y", lambda x, y: x * y + y)][form]
    v = f(a, k)
    solve = [F(a * a - v, a), F(3 * a - v, 2), F(v, a + 1)][form]
    back = [f"${a * a} - {a}k = {num(v)}$", f"${3 * a} - 2k = {num(v)}$", f"${a}k + k = {num(v)}$"][form]
    return Q(f"For all numbers $x$ and $y$, let $x {s} y = {text}$. If ${a} {s} k = {num(v)}$, what is the value of $k$?", solve, only(n for n in range(-80, 81) if f(a, n) == v),
             ok=lambda w: w != 0 and F(w).denominator < 10,
             wrong=[(f(k, a), "Puts $k$ first. The order matters here."), (-k, "Loses a sign."), (v, "Repeats the result without solving."), (f(a, v), "Applies the rule again to the result."), (k + a, "Adds the first number back at the end."), (F(v, a), f"Divides by {a} and stops."),
                    (k + 1, "Close, but put it back into the question and it does not work."), (k - 1, "Close, but put it back into the question and it does not work."), (v - a, "Subtracts instead of following the rule.")] if k > 0 else
                   [(-k, "Loses a sign."), (v, "Repeats the result without solving."), (k + 1, "Close, but put it back into the question and it does not work."), (k - 1, "Close, but put it back into the question and it does not work."), (k - 2, "Close, but put it back into the question and it does not work."), (F(v, a), f"Divides by {a} and stops."), (k + a, "Adds the first number back at the end.")],
             step=f"Replace $x$ with {a} and $y$ with $k$: {back}.", trap="The symbol means nothing on its own. Only the rule matters, and the first number goes in for $x$.",
             full=f"The rule gives {back}. Solving, $k = {num(k)}$. Check: ${a} {s} {'(' + num(k) + ')' if k < 0 else k} = {num(v)}$.",
             how="Solved the equation, then checked by trying every integer from -80 to 80.")


@gre(f"{ALG}.quadratics", 3, "use the square of a sum")
def sum_and_product(r):
    x, y = r.choice([(a, b) for a in range(-7, 10) for b in range(-7, 10) if a < b and a * b and a + b > 0])
    s, p = x + y, x * y
    ask, val, chk, line = r.choice([("x^2 + y^2", s * s - 2 * p, x * x + y * y, f"x^2 + y^2 = (x + y)^2 - 2xy = {s * s} - ({num(2 * p)})"), ("(x - y)^2", s * s - 4 * p, (x - y) ** 2, f"(x - y)^2 = (x + y)^2 - 4xy = {s * s} - ({num(4 * p)})")])
    return Q(f"If $x + y = {num(s)}$ and $xy = {num(p)}$, what is the value of ${ask}$?", val, chk, kind="number",
             step=f"${line}$.", trap="$(x + y)^2$ is not $x^2 + y^2$. The middle term $2xy$ has to come out." if "^2 +" in ask else "$(x - y)^2$ differs from $(x + y)^2$ by $4xy$, not $2xy$.",
             full=f"Start from $(x + y)^2 = x^2 + 2xy + y^2$. So ${line} = {num(val)}$. (Here $x$ and $y$ are ${num(x)}$ and ${num(y)}$, which gives the same value.)",
             how="Used the identity, then checked with the two numbers themselves.")


@gre(f"{ALG}.inequalities", 3, "test the corners of a range")
def greatest_product(r):
    a, b, p, q = r.randrange(2, 9), r.randrange(1, 8), r.randrange(2, 9), r.randrange(1, 8)
    big = r.random() < .5
    corners = [-a * -p, -a * q, b * -p, b * q]
    key = max(corners) if big else min(corners)
    grid = [F(i, 2) * F(j, 2) for i in range(-2 * a, 2 * b + 1) for j in range(-2 * p, 2 * q + 1)]
    if a * p == b * q or a * q == b * p:
        return None
    word = "greatest" if big else "least"
    pool = [(a * p, "The product of the two lower ends."), (b * q, "The product of the two upper ends, which misses the case where both numbers are negative."), (-a * q, "One lower end times one upper end."), (-b * p, "One lower end times one upper end."),
            (b * q - a * p, "Adds the products of the ends."), (-a * p, "Forgets that two negatives make a positive."), (-b * q, "Loses a sign."), (a * q, "Drops the minus sign."), (b * p, "Drops the minus sign."), (-a - p, "Adds the lower ends."), (b + q, "Adds the upper ends."), (0, "Stops at zero.")]
    return Q(f"If ${-a} \\le x \\le {b}$ and ${-p} \\le y \\le {q}$, what is the {word} possible value of $xy$?", key, max(grid) if big else min(grid), wrong=pool,
             step="The extreme values of a product are at the ends of the ranges, so multiply all four pairs of ends.", trap="Two negative ends multiply to a positive number, which can beat the product of the two largest values." if big else "The least product needs one negative and one positive number, not the two smallest numbers.",
             full=f"The four products are ${-a} \\times {-p} = {a * p}$, ${-a} \\times {q} = {-a * q}$, ${b} \\times {-p} = {-b * p}$ and ${b} \\times {q} = {b * q}$. The {word} is ${num(key)}$.",
             how="Multiplied the ends, then checked every half step in both ranges.")


@gre("quant.arithmetic.sequences", 3, "find the step from two terms")
def two_known_terms(r):
    i = r.randrange(3, 8)
    j = i + r.randrange(4, 10)
    d, first = r.choice([-7, -5, -4, -3, 3, 4, 5, 6, 7, 8]), r.randrange(-20, 60)
    seq = [first]
    while len(seq) < 40:
        seq.append(seq[-1] + d)
    k = r.randrange(j + 5, 38)
    ti, tj = seq[i - 1], seq[j - 1]
    step = F(tj - ti, j - i)
    key = ti + (k - i) * step
    return Q(f"In a certain sequence, each term after the first is found by adding the same number to the term before it. The {ordinal(i)} term is ${num(ti)}$ and the {ordinal(j)} term is ${num(tj)}$. What is the {ordinal(k)} term?", key, seq[k - 1],
             ok=lambda v: F(v).denominator == 1,
             wrong=[(ti + k * step, f"Adds {k} steps to the {ordinal(i)} term. Only {k - i} steps are needed."), (key + d, "One step too many."), (key - d, "One step too few."), (tj + k * step, f"Adds {k} steps to the {ordinal(j)} term."), (first + k * step, f"Adds {k} steps to the first term, when {k - 1} are needed."),
                    (F(tj - ti, j - i + 1) * (k - i) + ti, f"Counts the terms from the {ordinal(i)} to the {ordinal(j)}, not the steps between them."), (k * step, "Leaves out the starting value."), (ti + (tj - ti) * 2, "Doubles the gap between the two known terms."), (key + 2 * d, "Two steps too many."), (key - 2 * d, "Two steps too few.")],
             step=f"From the {ordinal(i)} term to the {ordinal(j)} there are {j - i} steps, so each step is ${num(tj - ti)} \\div {j - i} = {num(d)}$.", trap="Count steps, not terms. There is always one fewer.",
             full=f"The common difference is ${num(d)}$. From the {ordinal(j)} term to the {ordinal(k)} is {k - j} more steps: ${num(tj)} + {k - j} \\times {'(' + num(d) + ')' if d < 0 else d} = {num(key)}$.",
             how="Used the step size, then checked by writing out the sequence.")


@gre("quant.arithmetic.ratios", 2, "turn an equation into a ratio")
def ratio_from_equation(r):
    a, b, k = r.randrange(2, 10), r.randrange(2, 10), r.choice([2, 3, 4, 5, 6])
    if gcd(a, b) > 1 or a == b or gcd(k, a) == a:
        return None
    x, y = r.choice([("x", "y"), ("a", "b"), ("p", "q")])
    v = 420 * a * k
    u = F(b * v, a * k)
    left, right = fr(f"{a}{x}", b), fr(y, k)
    return Q(f"If ${left} = {right}$ and ${y} \\ne 0$, what is the value of ${fr(x, y)}$?", F(b, a * k), u / v,
             wrong=[(F(a * k, b), f"Upside down: this is ${fr(y, x)}$."), (F(a, b * k), f"Multiplies by {a} and divides by {b}. It should be the reverse."), (F(b * k, a), f"Multiplies by {k} instead of dividing."), (F(b, a), f"Leaves out the {k}."), (F(k, a * b), "Moves every number to the wrong side."),
                    (F(1, k), "Reads only the right side."), (F(a, b), "Copies the fraction on the left."), (F(b, a + k), f"Adds {a} and {k} instead of multiplying.")],
             step=f"Multiply both sides by {m(F(b, a))}, then divide by ${y}$.", trap=f"The question asks for ${fr(x, y)}$, not ${fr(y, x)}$. Check with easy numbers.",
             full=f"Multiplying both sides by {m(F(b, a))} gives ${x} = {fr(b, a)} \\times {right} = {fr(str(b) + y, a * k)}$. Dividing by ${y}$, ${fr(x, y)} = {num(F(b, a * k))}$.",
             how="Rearranged, then checked by picking a value for one letter and working out the other.")


@gre(f"{ALG}.inequalities", 2, "flip the sign when dividing by a negative")
def flip_the_sign(r):
    a, b, edge = -r.randrange(2, 8), r.randrange(-15, 16), r.randrange(-8, 9)
    k = edge + r.choice([-2, -1, 0, 0, 1, 2])
    if not b:
        return None
    lt = r.random() < .5
    rhs = a * edge + b
    # ax + b < rhs with a < 0 means x > edge
    above = lt
    key = ("A" if k <= edge else "D") if above else ("B" if k >= edge else "D")
    xs = [F(n, 4) for n in range(-200, 201)]
    pairs = [(x, k) for x in xs if (a * x + b < rhs) == lt and a * x + b != rhs]
    sym, flip = ("<", ">") if lt else (">", "<")
    return Q(qc(f"${lin(a, b)} {sym} {num(rhs)}$", m("x"), m(k)), key, relate(pairs), kind="qc",
             wrong=[("A", f"This needs every possible $x$ to be above ${num(k)}$. The solution is $x {flip} {num(edge)}$."), ("B", f"This needs every possible $x$ to be below ${num(k)}$. The solution is $x {flip} {num(edge)}$."), ("C", f"$x$ takes many values, so it cannot always equal ${num(k)}$."),
                    ("D", f"The solution is $x {flip} {num(edge)}$, and all of it lies on one side of ${num(k)}$.")],
             step=f"Subtract, then divide by ${a}$ and flip the sign: $x {flip} {num(edge)}$.", trap="Dividing by a negative number reverses the inequality.",
             full=f"${lin(a, b)} {sym} {num(rhs)}$ becomes ${lin(a, 0)} {sym} {num(rhs - b)}$, so $x {flip} {num(edge)}$. " + (f"Some of those values are above ${num(k)}$ and some are not, so the relationship cannot be determined." if key == "D" else f"Every such value is {'greater' if key == 'A' else 'less'} than ${num(k)}$, so Quantity {key} is greater."),
             how="Solved the inequality, then checked quarter steps from -50 to 50.")


@gre(f"{ARITH}.exponents", 3, "rewrite with one base")
def same_base(r):
    b = r.choice([2, 3])
    p, q = r.choice([(1, 2), (1, 3), (2, 3), (2, 1), (3, 2), (3, 1), (2, 5) if b == 2 else (1, 4)])
    u, v = r.randrange(-3, 9), r.randrange(-4, 9)
    key = F(q * v - p * u, p - q)
    if key.denominator > 3 or not u or not v or key <= 0:
        return None
    L, R = b**p, b**q
    sols = [F(n, 6) for n in range(1, 400) if p * (F(n, 6) + u) == q * (F(n, 6) + v)]
    return Q(f"If ${pw(L, lin(1, u))} = {pw(R, lin(1, v))}$, what is the value of $x$?", key, only(sols),
             wrong=[(F(v - u, 1), "Sets the exponents equal without matching the bases."), (F(u - v, 1), "Sets the exponents equal without matching the bases, with a sign lost."), (F(v - p * u, p - q), f"Multiplies the ${num(u)}$ but not the ${num(v)}$."), (F(q * v - u, p - q), f"Multiplies the ${num(v)}$ but not the ${num(u)}$."),
                    (F(q * v + p * u, abs(p - q)), "Loses a sign when collecting terms."), (F(abs(q * v - p * u), p + q), "Adds the coefficients of $x$ instead of subtracting."), (key + 1, "Close, but put it back into the question and it does not work."), (F(abs(v - u), abs(p - q)), "Multiplies only the $x$ by the power, not the whole exponent."), (key * 2, "Doubles the answer.")],
             step=f"Write both sides as powers of {b}: ${pw(b, f'{p}({lin(1, u)})' if p > 1 else lin(1, u))} = {pw(b, f'{q}({lin(1, v)})' if q > 1 else lin(1, v))}$.", trap="Multiply the whole exponent, not only the $x$.",
             full=f"With the same base the exponents are equal: ${lin(p, p * u)} = {lin(q, q * v)}$. Solving, $x = {num(key)}$.",
             how="Matched the bases, then checked by trying values in steps of one sixth.")


# ---- word problems ----
@gre(f"{WORD}.rates", 3, "closing speed")
def catching_up(r):
    slow, extra, head = r.choice([40, 45, 48, 50, 54, 60]), r.choice([6, 8, 10, 12, 15, 20]), r.choice([F(1, 2), F(1, 3), F(3, 4), F(1), F(3, 2), F(2)])
    fast = slow + extra
    t = slow * head / extra
    if t.denominator not in (1, 2) or t > 9:
        return None
    pos_a, pos_b, clock, dt = slow * head, F(0), F(0), F(1, 12)
    while pos_b < pos_a:
        pos_a, pos_b, clock = pos_a + slow * dt, pos_b + fast * dt, clock + dt
    late = f"{int(head * 60)} minutes" if head < 1 else plural(head, "hour")
    x, y, road = r.choice([("A freight train", "an express train", "on a parallel track"), ("A delivery van", "a motorcycle", "along the same road"), ("A tour bus", "a car", "along the same road")])
    the = "the" + y[y.index(" "):]
    return Q(f"{x} leaves a depot at a constant {slow} miles per hour. Exactly {late} later, {y} leaves the same depot {road} in the same direction at a constant {fast} miles per hour. How many hours after {the} leaves does it catch up?",
             t, clock, show=dec, ok=lambda v: F(v).denominator in (1, 2, 4),
             wrong=[(t + head, "Counts from the time the first one left."), (F(slow * head, fast), "Divides the head start by the faster speed, as if the first one had stopped."), (F(slow * head, slow + fast), "Adds the speeds, as if they were moving toward each other."), (F(fast * head, extra), "Uses the wrong speed for the head start."),
                    (head, "Repeats the head start in hours."), (t * 2, "Doubles the time."), (t / 2, "Halves the time."), (F(fast, extra), "Divides the speeds and ignores the head start."), (t + F(1, 2), "Close, but put it back into the question and it does not work.")],
             step=f"The gap is ${slow} \\times {num(head)} = {num(slow * head)}$ miles, and it closes at {extra} miles per hour.", trap=f"Divide the gap by the difference of the speeds, {extra}, not by {fast}.",
             full=f"When {the} sets out, the gap is {dec(slow * head)} miles. It gains {fast} − {slow} = {extra} miles each hour, so it needs {dec(slow * head)} ÷ {extra} = {dec(t)} hours.",
             how="Used the closing speed, then checked by moving both along in five-minute steps.")


@gre(f"{WORD}.mixtures", 3, "track the part that stays the same")
def add_water(r):
    vol, a, b = r.choice([12, 16, 18, 20, 24, 30, 36, 40]), r.choice([20, 25, 30, 35, 40, 45]), r.choice([10, 12, 15, 16, 20, 25, 30])
    if b >= a:
        return None
    pure = F(vol * a, 100)
    key = pure * 100 / b - vol
    if key.denominator != 1:
        return None
    what, unit = r.choice([("salt", "liters"), ("sugar", "ounces"), ("acid", "liters"), ("alcohol", "ounces")])
    return Q(f"How many {unit} of water must be added to {vol} {unit} of a solution that is {a} percent {what} to make a solution that is {b} percent {what}?", key, only(w for w in range(0, 500) if pure * 100 == b * (vol + w)),
             wrong=[(pure * 100 / b, "The total volume at the end, not the water added."), (F(vol * (a - b), 100), "Takes the drop in percent of the starting volume."), (F(vol * (a - b), a), "Finds how much to pour out, not how much to add."), (pure, f"The amount of {what}."), (F(vol * b, a), "Scales the volume down, not up."),
                    (vol, "Assumes the volume doubles."), (key + pure, f"Counts the {what} as water."), (F(a - b), "Subtracts the percents."), (vol - pure, "The water already in the solution."), (key * 2, "Doubles the water.")],
             step=f"The amount of {what} does not change: {dec(pure)} {unit}. It must be {b} percent of the new total.", trap="The percent is of the new, larger volume. Do not take it of the starting volume.",
             full=f"There are {dec(pure)} {unit} of {what}. If that is {b} percent of the new total, the total is {dec(pure)} ÷ {dec(F(b, 100))} = {dec(pure * 100 / b)} {unit}. So {dec(pure * 100 / b)} − {vol} = {dec(key)} {unit} of water were added.",
             how="Kept the solute fixed, then checked by trying every whole amount of water.")


@gre(f"{WORD}.work", 2, "add rates, not times")
def finish_the_job_together(r):
    a, b = r.choice([(a, b) for a in range(3, 61) for b in range(a + 1, 73) if a * b % (a + b) == 0])
    key = F(a * b, a + b)
    both = next(F(t, 60) for t in range(1, 6000) if F(t, 60) / a + F(t, 60) / b == 1)
    if r.random() < .5:
        a, b = b, a
    x, y, job = r.choice([("One printer", "a second", "run a batch of leaflets"), ("One pump", "a second", "empty a flooded basement"), ("One baker", "a second", "ice an order of cakes")])
    return Q(f"{x} working alone at a constant rate can {job} in {a} hours, and {y} can do it in {b} hours. Working together at these rates, how many hours will they take?", key, both,
             wrong=[(F(a + b, 2), "Averages the two times. Together they must be faster than either one."), (F(a + b), "Adds the times."), (F(abs(a - b)), "Subtracts the times."), (F(a + b, 4), "Averages the times and halves the result."), (F(1, a) + F(1, b), "The share done in one hour, not the time."), (F(min(a, b), 2), "Assumes both work at the faster rate."),
                    (key + 1, "Close, but put it back into the question and it does not work."), (key + 2, "Close, but put it back into the question and it does not work."), (F(max(a, b), 2), "Assumes both work at the slower rate."), (F(min(a, b)), "The faster one alone.")],
             step=f"In one hour they do ${fr(1, a)} + {fr(1, b)} = {num(F(1, a) + F(1, b))}$ of the job.", trap=f"The answer must be less than {min(a, b)}, the time the faster one needs alone.",
             full=f"The rates add: ${fr(1, a)} + {fr(1, b)} = {num(F(1, a) + F(1, b))}$ of the job per hour. The time is the reciprocal, {m(key)} hours.",
             how="Added the rates, then checked minute by minute.")


@gre("quant.data_analysis.sets", 2, "count people in both groups once")
def both_groups(r):
    total, a, b = r.randrange(80, 260, 10), r.randrange(30, 120, 3), r.randrange(30, 120, 4)
    both = r.randrange(8, 30)
    none = total - (a + b - both)
    if none < 6 or both >= min(a, b) - 4:
        return None
    g, x, y = r.choice([("students in a school", "play a sport", "play an instrument"), ("employees at a firm", "speak Spanish", "speak French"), ("members of a gym", "swim", "lift weights")])
    return Q(f"Of the {total} {g}, {a} {x}, {b} {y}, and {none} do neither. How many do both?", a + b + none - total,
             only(k for k in range(0, min(a, b) + 1) if (a - k) + (b - k) + k + none == total), kind="number",
             figure={"kind": "venn", "sets": [{"label": x.capitalize()}, {"label": y.capitalize()}], "regions": {"01": "?", "none": none}} if r.random() < .4 else None,
             step=f"{total} − {none} = {total - none} do at least one, and {a} + {b} = {a + b} counts those who do both twice.", trap=f"Take out the {none} who do neither before you compare.",
             full=f"At least one: {total} − {none} = {total - none}. Adding the two groups gives {a + b}, which is {a + b - total + none} too many. Those are the people counted twice, so {both} do both.",
             how="Used the overlap rule, then checked by trying every possible overlap.")


@gre(f"{WORD}.profit", 3, "profit on part, loss on the rest")
def mixed_sale(r):
    n, cost, up, down = r.choice([40, 50, 60, 80, 100, 120]), r.randrange(10, 60, 5), r.choice([20, 30, 40, 50, 60]), r.choice([10, 20, 25, 40])
    part = r.choice([F(1, 2), F(3, 5), F(3, 4), F(2, 5), F(7, 10)])
    k = n * part
    if k.denominator != 1:
        return None
    key = part * up - (1 - part) * down
    if key <= 0 or key.denominator > 2:
        return None
    take = sum(F(cost) * (100 + up if i < k else 100 - down) / 100 for i in range(n))
    thing = r.choice(["lamps", "backpacks", "chess sets", "umbrellas"])
    return Q(f"A shop bought {n} {thing} at {usd(cost)} each. It sold {int(k)} of them for {up} percent more than it paid and the rest for {down} percent less than it paid. The shop's total profit was what percent of the total cost?", key, (take - n * cost) * 100 / (n * cost), show=pct,
             wrong=[(F(up - down), "Subtracts the percents as if the two groups were the same size."), (F(up - down, 2), "Averages the percents as if the two groups were the same size."), (part * up, "Leaves out the loss on the rest."), (part * up + (1 - part) * down, "Adds the loss as if it were a gain."), ((1 - part) * up - part * down if (1 - part) * up > part * down else None, "Swaps the two groups."),
                    (F(up), "Uses only the first group."), (key + 5, "Close, but no right step leads to it."), (key * 2, "Doubles the percent."), ((1 - part) * down, "The loss alone, as a percent of all the cost."), (key + 100, "Revenue as a percent of cost, not profit.")],
             step=f"Weight each percent by its share: {m(part)} of {up} less {m(1 - part)} of {down}.", trap="The groups are different sizes, so the percents cannot simply be subtracted." if part != F(1, 2) else "Each half counts for half. Do not subtract the percents outright.",
             full=f"Cost: {n} × {usd(cost)} = {usd(n * cost)}. Gain on {int(k)}: {usd(k * cost * F(up, 100))}. Loss on {int(n - k)}: {usd((n - k) * cost * F(down, 100))}. Profit: {usd(take - n * cost)}, which is {pct(key)} of {usd(n * cost)}.",
             how="Weighted the percents, then checked by adding up every sale.")
