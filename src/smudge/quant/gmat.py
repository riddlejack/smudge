"""GMAT Quantitative Reasoning templates: problem solving. No geometry, no calculator, five choices."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import permutations, product
from math import factorial, gcd, isqrt, lcm, perm

from smudge.quant.kit import Q, dec, fr, join, lin, m, num, only, par, pct, people, plural, poly, pw, root, template, two, usd, words

gmat = partial(template, "gmat")
DOT = r"\cdot"
NUM, ALG, WORD, COUNT = "quant.arithmetic_number", "quant.algebra", "quant.word_rates", "quant.counting_prob"


# ---- arithmetic and number properties ----
@gmat(f"{NUM}.digits", 2, "write a number by its digits")
def digits_reversed(r):
    t, u = r.randrange(1, 10), r.randrange(1, 10)
    if t <= u + 1:
        return None
    n = 10 * t + u
    d, s = 9 * (t - u), t + u
    found = [k for k in range(10, 100) if k % 10 and k - int(str(k)[::-1]) == d and sum(map(int, str(k))) == s]
    big, small = F(s + F(d, 9), 2), F(s - F(d, 9), 2)
    return Q(f"The sum of the digits of a two-digit number is {s}. When the digits are reversed, the new number is {d} less than the original number. What is the original number?", 10 * big + small, only(found), ok=lambda v: 10 <= v <= 99,
             wrong=[(10 * u + t, "The reversed number, not the original."), *[(10 * a + s - a, f"The digits add to {s}, but reversing changes the number by {9 * abs(2 * a - s)}.") for a in range(max(1, s - 9), min(9, s) + 1) if a not in (t, u)], (n - d + 9, "Close, but no right step leads to it."), (d + s, "Adds the two given numbers."), (d, "The difference itself."), (n + 9, f"Its digits do not add to {s}."), (n - 9 if n > 20 else None, f"Reversing it does not change it by {d}.")],
             step=f"Reversing a two-digit number changes it by 9 times the difference of the digits, so the digits differ by {t - u}.", trap="Check which number is the larger one. The original is.",
             full=f"With digits $t$ and $u$, $(10t + u) - (10u + t) = 9(t - u) = {d}$, so $t - u = {t - u}$. With $t + u = {s}$, $t = {t}$ and $u = {u}$. The number is {n}.",
             how="Solved for the digits, then checked every two-digit number.")


@gmat(f"{NUM}.divisibility", 3, "meet two remainder conditions")
def two_remainders(r):
    p, q = r.choice([(5, 7), (4, 7), (5, 8), (6, 7), (4, 9), (5, 9), (7, 8), (7, 9), (3, 11), (5, 11), (8, 9), (5, 12)])
    a, b = r.randrange(1, p), r.randrange(1, q)
    if a == b or p - a == q - b:
        return None
    first = only(n for n in range(p * q) if n % p == a and n % q == b)
    listed = [n for n in range(b, p * q, q)]
    at = next(i for i, n in enumerate(listed) if n % p == a)
    if first < 10 or at < 2:
        return None
    item, unit = r.choice([("chairs", "rows"), ("tiles", "stacks"), ("jars", "crates")])
    return Q(f"When the {item} in a storeroom are put in {unit} of {p}, {words(a)} {'is' if a == 1 else 'are'} left over. When they are put in {unit} of {q}, {words(b)} {'is' if b == 1 else 'are'} left over. What is the least number of {item} that could be in the storeroom?", listed[at], first, ok=lambda v: 0 < v,
             wrong=[*[(n, f"Leaves {b} over in {unit} of {q}, but {n % p} over in {unit} of {p}.") for n in listed if n != first and n > q], *[(n, f"Leaves {a} over in {unit} of {p}, but {n % q} over in {unit} of {q}.") for n in range(a, p * q, p) if n != first and n > p], (first + p * q, "Fits both conditions, but it is not the least.")],
             step=f"List the numbers that leave {b} when divided by {q}, and stop at the first that leaves {a} when divided by {p}.", trap="Work with the larger divisor. The list is shorter.",
             full=f"Numbers that leave {b} over in {unit} of {q}: {', '.join(map(str, listed[:at + 1]))}. The first that leaves {a} when divided by {p} is {first}, since {first} = {p} × {first // p} + {a}.",
             how=f"Listed one condition until the other held, then checked every number up to {p * q}.")


@gmat(f"{NUM}.divisibility", 3, "count divisors from prime factors")
def odd_divisors(r):
    e2, p, e, q, f = r.randrange(1, 5), 3, r.randrange(1, 4), r.choice([5, 7, 11]), r.randrange(1, 3)
    n = 2**e2 * p**e * q**f
    if n > 6000:
        return None
    ask = r.choice(["odd", "even", "all"])
    total, odd = (e2 + 1) * (e + 1) * (f + 1), (e + 1) * (f + 1)
    key = {"odd": odd, "even": total - odd, "all": total}[ask]
    slow = sum(1 for d in range(1, n + 1) if n % d == 0 and (ask == "all" or d % 2 == (ask == "odd")))
    form = f"2^{e2} \\times 3^{e} \\times {q}^{f}".replace("^1", "")
    line = {"odd": f"An odd divisor uses no 2s, so choose only the powers of 3 and {q}: {e + 1} × {f + 1} = {odd}.", "even": f"An even divisor needs at least one 2, so there are {e2} choices for the 2s: {e2} × {e + 1} × {f + 1} = {total - odd}.", "all": f"Choose each power on its own: {e2 + 1} × {e + 1} × {f + 1} = {total}."}[ask]
    return Q(f"How many {'' if ask == 'all' else ask + ' '}positive divisors does {n:,} have?", key, slow,
             wrong=[(total, "Counts every divisor."), (odd, "Counts the odd divisors."), (total - odd, "Counts the even divisors."), (e2 * e * f, "Multiplies the exponents without adding 1 to each."), (e2 + e + f, "Adds the exponents."), (total - 1, "Leaves out one divisor."), (total - 2, "Leaves out 1 and the number itself."), (e * f, "Multiplies the exponents without adding 1."), (e2 + e + f + 3, "Adds where it should multiply."), (key + 1, "Counts one too many."), (key + 2, "Counts two too many.")],
             step=f"Factor: ${n:,} = {form}$.".replace(",", "{,}", 1) if n > 999 else f"Factor: ${n} = {form}$.", trap="An exponent of $k$ gives $k + 1$ choices, because the power can be zero.", full=f"${form}$. {line}", how="Used the exponents, then checked every number up to the one given.")


@gmat("quant.word_rates.percents", 2, "chain two percent statements")
def percent_of_a_percent(r):
    p, q = r.choice([20, 25, 30, 40, 50, 60, 75, 80, 90]), r.choice([10, 20, 25, 40, 50, 60])
    more = r.random() < .6
    k = F(p * (100 + q if more else 100 - q), 100)
    cost = F(1000)
    b = cost + cost * q / 100 if more else cost - cost * q / 100
    if k.denominator > 2 or k == p:
        return None
    A, B, C = r.choice([("Marta's rent", "Ivan's rent", "Lucy's rent"), ("the March budget", "the February budget", "the January budget"), ("the population of Ashby", "the population of Brent", "the population of Corley")])
    return Q(f"{A[0].upper() + A[1:]} is {p} percent of {B}, and {B} is {q} percent {'greater' if more else 'less'} than {C}. {A[0].upper() + A[1:]} is what percent of {C}?", k, b * p / 100 / cost * 100, show=pct,
             wrong=[(F(p * q, 100), "Multiplies the two percents and drops the 100."), (F(p + q), "Adds the percents."), (F(abs(p - q)), "Subtracts the percents."), (F(p * (100 - q if more else 100 + q), 100), f"Uses {'less' if more else 'greater'} in place of {'greater' if more else 'less'}."), (F(100 + q if more else 100 - q), f"Gives {B} as a percent of {C}."), (F(p), f"Compares with {B} instead."), (F(100 - p), "Subtracts from 100."), (k + 5, "Close, but no right step leads to it."), (k + 10, "Close, but no right step leads to it.")],
             step=f"Multiply: ${dec(F(p, 100))} \\times {dec(F(100 + q if more else 100 - q, 100))}$.", trap=f"{q} percent {'greater' if more else 'less'} means {100 + q if more else 100 - q} percent of the amount, not {q} percent.",
             full=f"Let {C} be 100. Then {B} is {100 + q if more else 100 - q}, and {p} percent of that is {dec(k)}.", how="Multiplied the factors, then checked with an amount of 1,000.")


@gmat(f"{NUM}.number_properties", 3, "consecutive numbers around their average")
def consecutive_sum(r):
    n, gap = r.choice([5, 6, 7, 8, 9, 10, 11]), r.choice([1, 2, 2])
    first = r.randrange(5, 60)
    xs = [first + gap * i for i in range(n)]
    s = sum(xs)
    kind = "consecutive integers" if gap == 1 else f"consecutive {'odd' if first % 2 else 'even'} integers"
    big = r.random() < .5
    mid = F(s, n)
    key = mid + F(gap * (n - 1), 2) * (1 if big else -1)
    st = only(k for k in range(1, 200) if sum(k + gap * i for i in range(n)) == s)
    w = "greatest" if big else "least"
    sg = 1 if big else -1
    return Q(f"The sum of {words(n)} {kind} is {s}. What is the {w} of these integers?", key, st + gap * (n - 1) if big else st, ok=lambda v: F(v).denominator == 1 and v > 0,
             wrong=[(mid, "The average, which is the middle of the list."), (mid - F(gap * (n - 1), 2) * sg, f"The {'least' if big else 'greatest'} of them."), (key + gap * sg, "One step too far."), (key - gap * sg, "One step short."), (mid + F(n - 1, 2) * sg if gap == 2 else mid + (n - 1) * sg, f"Moves {'1' if gap == 2 else '2'} at a time instead of {gap}."), (mid + gap * n * sg, "Counts from the middle as if it were the end."), (key + 2 * gap * sg, "Two steps too far."), (key - 2 * gap * sg, "Two steps short.")],
             step=f"The average is {s} ÷ {n} = {dec(mid)}, and the numbers sit evenly around it.", trap=f"The {w} number is {dec(F(n - 1, 2))} steps from the average, not {n}." + (" Each step is 2." if gap == 2 else ""),
             full=f"From the average, {dec(mid)}, go {'up' if big else 'down'} {dec(F(n - 1, 2))} steps of {gap}: {dec(mid)} {'+' if big else '−'} {dec(F(gap * (n - 1), 2))} = {dec(key)}. The list runs from {xs[0]} to {xs[-1]}.", how="Used the average, then checked by trying each starting number.")


@gmat(f"{NUM}.exponents", 3, "factor out the smallest power")
def factor_the_powers(r):
    b, n, i, j = r.choice([2, 3, 5]), r.randrange(6, 30), r.choice([2, 3]), r.choice([1, 2])
    if i == j:
        return None
    sg = r.choice([1, -1])
    top, bot = b**i - sg, b**j + sg
    key = F(top, bot)
    if key.denominator > 9 or key == 1:
        return None
    big = F(b ** (n + i) - sg * b**n, b ** (n + j) + sg * b**n)
    S = "-" if sg > 0 else "+"
    T = "+" if sg > 0 else "-"
    return Q(f"${fr(f'{pw(b, n + i)} {S} {pw(b, n)}', f'{pw(b, n + j)} {T} {pw(b, n)}')} =$", key, big,
             wrong=[(F(b ** (i - j)), "Cancels the matching terms, which is not allowed inside a sum."), (F(b**i, b**j + 1), "Loses the 1 left over in the top."), (F(b**i - 1, b**j - 1) if b**j > 1 else None, "Mixes up the plus and the minus."), (F(b**i + 1, b**j + 1), "Mixes up the plus and the minus."), (F(top), "Leaves out the bottom."), (F(b), "Divides only the bases."), (F(i, j), "Divides the exponents."), (F(1, bot), "Loses the top."), (F(b**i), f"Divides ${pw(b, n + i)}$ by ${pw(b, n)}$ and stops."), (F(bot, top), "Upside down."), (key + 1, "Close, but no right step leads to it.")],
             step=f"Every term has a factor of ${pw(b, n)}$. Take it out of the top and the bottom.", trap="You cannot cancel single terms of a sum. Factor first, then cancel.",
             full=f"Top: ${pw(b, n)}({pw(b, i)} {S} 1) = {pw(b, n)} \\times {top}$. Bottom: ${pw(b, n)}({b if j == 1 else pw(b, j)} {T} 1) = {pw(b, n)} \\times {bot}$. The powers cancel and leave {m(key)}.", how="Factored, then checked by computing the full numbers.")


@gmat(f"{NUM}.divisibility", 3, "even exponents make a square")
def make_a_square(r):
    k = r.choice([24, 45, 54, 60, 63, 72, 75, 84, 90, 96, 98, 108, 120, 126, 132, 150, 168, 175, 180, 189, 220, 240, 252, 280, 300, 350, 360])
    cube = r.random() < .3
    need, left, d, facs = 1, k, 2, []
    while left > 1:
        e = 0
        while left % d == 0:
            left, e = left // d, e + 1
        if e:
            facs.append((d, e))
            need *= d ** (-e % (3 if cube else 2))
        d += 1
    P = 3 if cube else 2
    slow = next(n for n in range(1, 60000) if round((k * n) ** (1 / P)) ** P == k * n)
    if need == 1 or need == k or need > 2000:
        return None
    rad = 1
    for p, _ in facs:
        rad *= p
    form = " \\times ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in facs)
    kind = "cube" if cube else "square"
    return Q(f"If $n$ is a positive integer and ${k}n$ is the {kind} of an integer, what is the least possible value of $n$?", need, slow,
             wrong=[(k, "Works, but a smaller number does too." if not cube else "Gives a square, not a cube."), (rad, "Multiplies all the primes together, whether they are needed or not."), *[(p, f"Fixes the {p}s and nothing else.") for p, _ in facs], (F(k, need), f"Divides {k} by the answer."), (need * 4, "Works, but a smaller number does too." if not cube else "Leaves the 2s wrong."), (need * facs[-1][0], f"Has one factor of {facs[-1][0]} too many."), (need * 2, "Has one factor of 2 too many."), (need * 3, "Has one factor of 3 too many.")],
             step=f"Factor: ${k} = {form}$. Every exponent must become a multiple of {P}.", trap="Only primes whose exponents fall short need another factor. Leave the rest alone.",
             full=f"${k} = {form}$. To reach multiples of {P}, multiply by {need}. Then ${k} \\times {need} = {k * need} = {round((k * need) ** (1 / P))}^{P}$.", how="Read the exponents, then checked by trying n = 1, 2, 3 and so on.")


@gmat("quant.word_rates.ratios", 2, "join two ratios")
def linked_ratios(r):
    a, b, p, q = r.randrange(2, 8), r.randrange(2, 8), r.randrange(2, 8), r.randrange(2, 8)
    if gcd(a, b) > 1 or gcd(p, q) > 1 or b == p:
        return None
    k = lcm(b, p)
    x, y, z = a * k // b, k, q * k // p
    g = gcd(gcd(x, y), z)
    x, y, z = x // g, y // g, z // g
    t = r.randrange(2, 9)
    total = t * (x + y + z)
    if total > 400:
        return None
    A, B, C, where = r.choice([("oak", "birch", "maple", "trees in a park"), ("novels", "biographies", "atlases", "books in a donation box"), ("vans", "trucks", "sedans", "vehicles in a fleet")])
    slow = only((i, j, total - i - j) for i in range(1, total) for j in range(1, total - i) if i * b == j * a and j * q == (total - i - j) * p)
    return Q(f"Among the {total} {where}, the ratio of {A} to {B} is {a} to {b}, and the ratio of {B} to {C} is {p} to {q}. The {where.split()[0]} are all {A}, {B}, or {C}. How many are {C}?", F(total * z, x + y + z), slow[2], ok=lambda v: F(v).denominator == 1 and v < total,
             wrong=[(t * x, f"The number that are {A}."), (t * y, f"The number that are {B}."), (F(total * q, a + b + q), f"Adds {a}, {b} and {q} without matching the two ratios."), (F(total * q, p + q), f"Splits everything between {B} and {C}."), (F(total, 3), "Splits the total evenly."), (F(total * q, a + b + p + q), "Adds all four numbers in the ratios."), (total - t * z, f"The number that are not {C}."), (t * z + t, "One part too many."), (t * z - t, "One part too few."), (t, "The size of one part.")],
             step=f"Scale both ratios so the number for {B} matches: {A} to {B} to {C} is {x} : {y} : {z}.", trap=f"The two ratios use different numbers for {B}, {b} and {p}, so they cannot be joined until those match.",
             full=f"Scale the ratios so {B} is the same in both: {x} : {y} : {z}. That is {x + y + z} parts, and {total} ÷ {x + y + z} = {t} each. So {z} × {t} = {t * z} are {C}.", how="Joined the ratios, then checked every way to split the total.")


@gmat("quant.arithmetic_number.fractions", 2, "powers of ten in small numbers")
def shift_the_decimal(r):
    a, b, p, q, s = r.choice([2, 3, 4, 6, 8, 12, 15]), r.choice([3, 5, 7, 9, 11]), r.randrange(2, 6), r.randrange(1, 5), r.choice([2, 3, 4, 5, 6])
    top, d = a * b, a if a < 10 else 5
    x, y, z = F(a, 10**p), F(b, 10**q), F(d, 10**s)
    key = x * y / z
    lead, e = F(top, d), 0
    while lead >= 10:
        lead, e = lead / 10, e + 1
    e += s - p - q
    if lead.denominator != 1 or e == 0:
        return None
    sci = lambda v: f"${v[0]} \\times 10^{{{v[1]}}}$"  # noqa: E731
    return Q(f"${fr(f'({dec(x)})({dec(y)})', dec(z))} =$", (int(lead), e), next((int(lead), k) for k in range(-12, 12) if lead * F(10) ** k == key), show=sci, shuffle=False,
             wrong=[((int(lead), -e), "Has the sign of the power backward."), ((int(lead), e + 1), "One place off."), ((int(lead), e - 1), "One place off."), ((int(lead), -p - q - s), "Adds the places in the bottom number instead of subtracting them."), ((int(lead), e + 2), "Two places off."), ((int(lead), e - 2), "Two places off."), ((int(lead), s - p), f"Ignores the {dec(y)}.")],
             step=f"Write each number as a whole number times a power of ten: ${a} \\times 10^{{{-p}}}$, ${b} \\times 10^{{{-q}}}$, ${d} \\times 10^{{{-s}}}$.", trap="Dividing by a power of ten subtracts its exponent, so a negative exponent below the line is added back.",
             full=f"${fr(f'{a} ' + DOT + f' {b}', d)} = {num(F(top, d))}$, and the power is ${-p} - {q} + {s} = {s - p - q}$. " + ("" if e == s - p - q else f"That is ${num(F(top, d))} \\times 10^{{{s - p - q}}} = {num(lead)} \\times 10^{{{e}}}$."), how="Counted the powers of ten, then checked with exact fractions.")


# ---- algebra ----
@gmat(f"{ALG}.quadratics", 3, "clear the fraction to find a quadratic")
def quadratic_in_disguise(r):
    p, q = r.sample([x for x in range(-9, 10) if x], 2)
    if p * q > 0 or p + q == 0:
        return None
    s, k = p + q, -p * q
    ask = r.choice(["sum", "product", "greater"])
    sols = [x for x in range(-99, 100) if x and F(x) - F(k, x) == s]
    key = {"sum": s, "product": p * q, "greater": max(p, q)}[ask]
    chk = {"sum": sum(sols), "product": sols[0] * sols[1], "greater": max(sols)}[ask]
    text = {"sum": "What is the sum of all possible values of $x$?", "product": "What is the product of all possible values of $x$?", "greater": "What is the greatest possible value of $x$?"}[ask]
    pool = [(s, "The sum of the two solutions."), (p * q, "The product of the two solutions."), (max(p, q), "The greater solution."), (min(p, q), "The lesser solution."), (-s, "Loses a sign."), (k, "The number in the numerator."), (abs(p - q), "The distance between the solutions."), (-max(p, q), "Loses a sign in the factoring."), (s + k, "Adds the two numbers in the equation."), (key + 1, "Close, but put it back into the question and it does not work."), (0, "Treats the solutions as opposites."), (key - 2, "Close, but put it back into the question and it does not work.")]
    return Q(f"If $x - {fr(k, 'x')} = {num(s)}$, {text[0].lower() + text[1:]}", key, chk, wrong=pool, step=f"Multiply through by $x$: ${poly([1, -s, -k])} = 0$.", trap="Multiplying by $x$ turns this into a quadratic, so expect two solutions. Both are allowed here because neither is 0.",
             full=f"${poly([1, -s, -k])} = ({lin(1, -p)})({lin(1, -q)}) = 0$, so $x = {num(p)}$ or $x = {num(q)}$. The answer is ${num(key)}$.", how="Factored, then checked by trying every integer from -99 to 99.")


@gmat(f"{ALG}.functions", 3, "apply a function twice")
def function_twice(r):
    a, b, x = r.choice([2, 3, 4]), r.randrange(-9, 12), r.randrange(-6, 9)
    if not b or not x:
        return None
    f = lambda t: a * t + b  # noqa: E731
    v = f(f(x))
    key = F(v - a * b - b, a * a)
    return Q(f"The function $f$ is defined by $f(x) = {lin(a, b)}$. If $f(f(k)) = {num(v)}$, what is the value of $k$?", key, only(t for t in range(-200, 200) if f(f(t)) == v), ok=lambda w: w != 0 and F(w).denominator == 1,
             wrong=[(f(x), "The value of $f(k)$. Undo the function once more."), (F(v - b, a), "Undoes the function once."), (F(v - 2 * b, a * a), f"Forgets that the inner ${num(b)}$ is also multiplied by {a}."), (F(v - 2 * b, 2 * a), "Doubles the function instead of applying it twice."), (F(v - b, a * a), f"Takes off ${num(b)}$ only once."), (-x, "Loses a sign."), (x + 1, "Close, but put it back into the question and it does not work."), (x - 1, "Close, but put it back into the question and it does not work."), (x + 2, "Close, but put it back into the question and it does not work."), (x - 2, "Close, but put it back into the question and it does not work."), (F(v, a * a), f"Ignores the ${num(b)}$."), (f(v), "Applies the function forward instead of undoing it.")],
             step=f"Undo the outer $f$ first: ${lin(a, b, 'f(k)')} = {num(v)}$, so $f(k) = {num(f(x))}$.", trap="$f(f(k))$ is not $2f(k)$ or $f(k)^2$. Work from the outside in.",
             full=f"$f(k) = {num(F(v - b, a))}$. Then ${lin(a, b, 'k')} = {num(f(x))}$, so $k = {num(x)}$.", how="Undid the function twice, then checked by trying integers.")


@gmat("quant.counting_prob.sequences", 3, "run a rule backward")
def rule_backward(r):
    k, d, first, n = r.choice([2, 3]), r.randrange(1, 8), r.randrange(2, 12), r.choice([4, 5])
    seq = [first]
    while len(seq) < n:
        seq.append(k * seq[-1] - d)
    if seq[1] == first or seq[-1] > 900 or seq[-1] <= 0:
        return None
    back = F(seq[-1])
    for _ in range(n - 1):
        back = (back + d) / k
    return Q(f"In the sequence $a_1, a_2, a_3, \\ldots$, each term after the first is given by $a_n = {k}a_{{n-1}} - {d}$. If $a_{n} = {seq[-1]}$, what is the value of $a_1$?", back, only(x for x in range(-50, 200) if run(x, k, d, n) == seq[-1]), ok=lambda v: F(v).denominator == 1,
             wrong=[*[(v, f"This is $a_{i + 1}$.") for i, v in enumerate(seq[1:-1], 1)], (back + d, f"Adds {d} once too often."), (back - 1, "Close, but put it back into the question and it does not work."), (back + 1, "Close, but put it back into the question and it does not work."), (F(seq[-1] + d, k * (n - 1)), "Divides once by the total number of steps."), (F(seq[-1], k ** (n - 1)), f"Ignores the {d}."), (back + 2, "Close, but put it back into the question and it does not work."), (back * 2, "Doubles the answer.")],
             step=f"Undo each step in reverse: add {d}, then divide by {k}.", trap=f"The order flips when you go backward. Add {d} before you divide.", full="Going back from $a_" + f"{n}$: " + ", ".join(f"$a_{n - 1 - i} = ({seq[n - 1 - i]} + {d}) \\div {k} = {seq[n - 2 - i]}$" for i in range(n - 1)) + ".", how="Ran the rule backward, then checked by running it forward from each integer.")


def run(x, k, d, n):
    for _ in range(n - 1):
        x = k * x - d
    return x


@gmat(f"{ALG}.inequalities", 3, "a product is negative between its zeros")
def integers_between_zeros(r):
    p, q = -r.randrange(1, 9), r.randrange(2, 10)
    k = r.choice([1, 1, 2])
    strict = r.random() < .5
    lo, hi = p, F(2 * q + 1, 2) if k == 2 else F(q)
    sat = [x for x in range(-60, 61) if ((k * x - k * hi) * (x - lo) < 0 if strict else (k * x - k * hi) * (x - lo) <= 0)]
    top = q if k == 2 else q - 1 if strict else q
    bot = p + 1 if strict else p
    key = top - bot + 1
    sym = "<" if strict else "\\le"
    pos = [x for x in sat if x > 0]
    return Q(f"How many integers $x$ satisfy $({lin(k, -k * hi)})({lin(1, -lo)}) {sym} 0$?", key, len(sat),
             wrong=[(key + 1, "Counts one end that does not belong." if strict else "Counts one too many at the end."), (key - 1, "Forgets 0, or drops an end."), (len(pos), "Counts only the positive ones."), (key + 2, "Counts both ends that do not belong." if strict else "Counts beyond the ends."), (key - 2, "Leaves out both ends."), (q - p, "Subtracts the ends without checking which are included."), (abs(q + p) if q + p else None, "Loses a sign on one of the zeros."), (len([x for x in sat if x < 0]), "Counts only the negative ones."), (2, "Solves the equation instead of the inequality."), (key + 3, "Close, but no right step leads to it.")],
             step=f"The product is zero at $x = {num(lo)}$ and $x = {num(hi)}$, and negative between them.", trap=("The inequality is strict, so the zeros themselves do not count." if strict else "The zeros count here, because the product may equal 0.") + " And 0 is an integer.",
             full=f"The factors have opposite signs only when ${num(lo)} {sym} x {sym} {num(hi)}$. The integers there run from ${num(bot)}$ to {top}, which is {top} − ({bot}) + 1 = {key}.", how="Found the interval, then checked every integer from -60 to 60.")


@gmat("quant.algebra.absolute_value", 2, "both cases of an absolute value")
def absolute_value_solutions(r):
    a, x1 = r.choice([2, 3, 4, 5]), r.randrange(-9, 10)
    x2 = x1 + r.choice([2, 4, 6, 8, 10])
    s = F(a * (x1 + x2), 2)
    k = F(a * (x2 - x1), 2)
    if s == 0 or x1 * x2 == 0 or s.denominator > 1 or k.denominator > 1:
        return None
    ask = r.choice(["sum", "product"])
    sols = [F(n, 60) for n in range(-3000, 3001) if abs(F(a * n, 60) - s) == k]
    key = F(2 * s, a) if ask == "sum" else F(s * s - k * k, a * a)
    chk = sum(sols) if ask == "sum" else sols[0] * sols[1]
    return Q(f"If $|{lin(a, -s)}| = {num(k)}$, what is the {ask} of all possible values of $x$?", key, chk,
             wrong=[(x1, "One solution only."), (x2, "One solution only."), (x1 + x2, "The sum, not the product."), (x1 * x2, "The product, not the sum."), (s, f"The number inside the bars, not divided by {a}."), (F(s, a), "The midpoint of the solutions."), (-key, "Loses a sign."), (F(2 * k, a), "The distance between the solutions."), (key + 1, "Close, but no right step leads to it."), (key - 1, "Close, but no right step leads to it."), (2 * s, f"Adds the two cases but does not divide by {a}.")],
             step=f"Write both cases: ${lin(a, -s)} = {num(k)}$ and ${lin(a, -s)} = {num(-k)}$.", trap="Solving only the positive case gives one value. The word \"all\" is a hint that there are two.", full=f"The first case gives $x = {num(x2)}$ and the second gives $x = {num(x1)}$. Their {ask} is ${num(key)}$.", how="Solved both cases, then checked by searching in steps of one sixtieth.")


@gmat(f"{ALG}.equations", 3, "whole-number solutions")
def whole_number_solutions(r):
    a, b = r.choice([(2, 3), (3, 4), (3, 5), (2, 5), (4, 5), (3, 7), (2, 7), (4, 7), (5, 6), (5, 7), (5, 8)])
    n = r.randrange(5 * b, 18 * b)
    sols = [(x, (n - a * x) // b) for x in range(1, n) if n - a * x > 0 and (n - a * x) % b == 0]
    key = len(sols)
    if not 2 <= key <= 9:
        return None
    # Second method: step from the first solution. x goes up by b each time while y stays positive.
    x0 = next(x for x in range(1, b + 1) if (n - a * x) % b == 0)
    zeros = (n % a == 0) + (n % b == 0)
    x, y, who = r.choice([("small boxes", "large boxes", "A shipper packed"), ("short poems", "long poems", "A magazine printed"), ("blue tiles", "gray tiles", "A builder laid")])
    noun = {"small boxes": "books", "short poems": "pages", "blue tiles": "inches"}[x]
    line = {"books": f"{who} exactly {n} books into small boxes that hold {a} books each and large boxes that hold {b} books each. Every box was full, and at least one of each size was used.", "pages": f"{who} exactly {n} pages of poetry. Each short poem took {a} pages and each long poem took {b} pages, and there was at least one of each.", "inches": f"{who} a single row of tiles exactly {n} inches long, using blue tiles {a} inches long and gray tiles {b} inches long, with at least one of each."}[noun]
    return Q(f"{line} How many different combinations of {x} and {y} are possible?", (n - a * x0 - 1) // (a * b) + 1, key,
             wrong=[(key + zeros if zeros else key + 1, "Counts the cases that use only one kind." if zeros else "Counts one case too many."), (key - 1, "Stops one case early."), (n // b, f"Counts every possible number of {y}, whether or not the rest divides evenly."), (n // a, f"Counts every possible number of {x}, whether or not the rest divides evenly."), (n // (a + b), "Assumes equal numbers of each."), (key + 2, "Counts two cases too many."), (key - 2, "Stops two cases early."), (key * 2, "Counts each combination twice."), (key + 3, "Counts three cases too many.")],
             step=f"Solve ${two(a, b)} = {n}$ in positive integers. Find one solution, then trade {b} {x} for {a} {y} each time.", trap="Once you have one solution, the rest follow at a fixed step. Testing every value wastes time.",
             full="The pairs $(x, y)$ are " + ", ".join(f"({i}, {j})" for i, j in sols) + f". That is {key}.", how="Stepped from the first solution, then checked every value of x.")


@gmat(f"{ALG}.quadratics", 2, "sum and product of roots")
def the_other_root(r):
    p, q = r.sample([x for x in range(-9, 10) if x], 2)
    a = r.choice([1, 1, 2, 3])
    b, cc = -a * (p + q), a * p * q
    if p + q == 0:
        return None
    known_b = r.random() < .5
    # give the middle term and hide the constant, or the other way round
    eq = f"{poly([a, b, 0])} + k = 0" if known_b else f"{poly([a, 0], 'x').replace('x', 'x^2')} + kx {'-' if cc < 0 else '+'} {abs(cc)} = 0"
    key = F(-b, a) - p if known_b else F(cc, a * p)
    kval = cc if known_b else b
    roots = [x for x in range(-99, 100) if a * x * x + b * x + cc == 0]
    return Q(f"If $x = {num(p)}$ is one solution of the equation ${eq}$, where $k$ is a constant, what is the other solution?", key, only(x for x in roots if x != p), ok=lambda v: v != 0 and v != p,
             wrong=[(kval, "The value of $k$."), (-q, "Loses a sign."), (-p, "The opposite of the solution given."), (F(cc, a), "The product of the solutions."), (F(-b, a), "The sum of the solutions."), (q + 1, "Close, but put it back into the question and it does not work."), (q - 1, "Close, but put it back into the question and it does not work."), (p + q + 1 if q > 0 else p + q - 1, "Adds in place of dividing."), (F(b, a), "The sum of the solutions with the wrong sign."), (q * 2, "Doubles the answer."), (q - 2, "Close, but put it back into the question and it does not work.")],
             step=(f"The two solutions add to ${num(F(-b, a))}$." if known_b else f"The two solutions multiply to ${num(F(cc, a))}$."), trap="You can find $k$ first, but you do not need it. The question asks for the other solution.",
             full=(f"For $ax^2 + bx + c = 0$ the solutions add to $-\\frac{{b}}{{a}}$, here ${num(F(-b, a))}$. So the other is ${num(F(-b, a))} - {par(p)} = {num(q)}$." if known_b else f"For $ax^2 + bx + c = 0$ the solutions multiply to $\\frac{{c}}{{a}}$, here ${num(F(cc, a))}$. So the other is ${num(F(cc, a))} \\div {par(p)} = {num(q)}$.") + f" (Here $k = {num(kval)}$.)", how="Used the sum or product of the roots, then checked by trying integers in the full equation.")


@gmat(f"{ALG}.equations", 3, "check roots after squaring")
def square_root_equation(r):
    root_v, b = r.randrange(2, 9), r.randrange(-6, 9)
    x = root_v + b            # sqrt(x + a) = x - b
    a = root_v * root_v - x
    other = 2 * b + 1 - x     # from x^2 - (2b+1)x + b^2 - a = 0
    if a == 0 or not b or x == other or x == 0 or other == 0:
        return None
    real = [t for t in range(-200, 200) if t + a >= 0 and t - b >= 0 and isqrt(t + a) ** 2 == t + a and isqrt(t + a) == t - b]
    good = [t for t in (x, other) if t - b >= 0]
    ask = r.choice(["sum", "value"])
    if ask == "value" and len(good) > 1:
        return None
    key = sum(good)
    q_ = "What is the sum of all values of $x$ that satisfy" if ask == "sum" else "What value of $x$ satisfies"
    bad = other - b < 0
    return Q(f"{q_} ${root(lin(1, a))} = {lin(1, -b)}$?", key, sum(real),
             wrong=[(x + other, "Adds in a value that fails when put back in."), (other, "Fails when put back in: a square root is never negative."), (x * other, "Multiplies the two candidates."), (-x, "Loses a sign."), (root_v, "The value of the square root, not of $x$."), (x + 1, "Close, but put it back into the question and it does not work."), (x - 1, "Close, but put it back into the question and it does not work."), (root_v**2, "The number under the root, not $x$."), (x + 2, "Close, but put it back into the question and it does not work."), (x - 2, "Close, but put it back into the question and it does not work."), (abs(a), "The number inside the root.")],
             step=f"Square both sides and solve, giving $x = {num(max(x, other))}$ or $x = {num(min(x, other))}$. Then put each back in.", trap="Squaring can create a false solution. The right side has to be zero or more.",
             full=f"Squaring gives ${poly([1, -(2 * b + 1), b * b - a])} = 0$, so $x = {num(x)}$ or $x = {num(other)}$. With $x = {num(x)}$ both sides are {root_v}. With $x = {num(other)}$ the right side is ${num(other - b)}$" + (f", but the root is {num(b - other)}, so it fails. The answer is ${num(key)}$." if bad else f", which also works. The sum is ${num(key)}$."), how="Solved the squared equation and tested both values, then checked integers from -200 to 199.")


@gmat(f"{ALG}.equations", 2, "set up two equations")
def two_prices(r):
    p, q = r.randrange(3, 16), r.randrange(4, 25)
    a, b, a2, b2 = r.randrange(2, 7), r.randrange(2, 7), r.randrange(2, 7), r.randrange(2, 7)
    if p == q or a * b2 == b * a2 or (a, b) == (a2, b2):
        return None
    t1, t2 = a * p + b * q, a2 * p + b2 * q
    x, y, seller = r.choice([("notebook", "folder", "stationer"), ("sandwich", "salad", "café"), ("poster", "frame", "print shop")])
    sols = [(i, j) for i in range(0, 200) for j in range(0, 200) if a * i + b * j == t1 and a2 * i + b2 * j == t2]
    det = a * b2 - b * a2
    n1, n2 = r.randrange(1, 4), r.randrange(1, 4)
    if n1 == n2 or n1 * b == n2 * a or n1 * b2 == n2 * a2:          # equal numbers hide the swap, and an order like a given one has its price printed
        return None
    key = F(n1 * (t1 * b2 - b * t2) + n2 * (a * t2 - a2 * t1), det)
    pl = lambda n, w: f"{words(n)} {w if n == 1 else w + ('es' if w.endswith('ch') else 's')}"  # noqa: E731
    i, j = only(sols)
    return Q(f"At a {seller}, {pl(a, x)} and {pl(b, y)} cost {usd(t1)}, and {pl(a2, x)} and {pl(b2, y)} cost {usd(t2)}. What is the total cost of {pl(n1, x)} and {pl(n2, y)}?", key, n1 * i + n2 * j, show=usd,
             wrong=[(p, f"The price of one {x}."), (q, f"The price of one {y}."), (n1 * q + n2 * p, "Swaps the two prices."), (p + q, "One of each." if (n1, n2) != (1, 1) else ""), (F(t1 + t2, 2), "Averages the two totals."), (abs(t1 - t2), "Subtracts the two totals."), (key + p, f"One {x} too many."), (key + q, f"One {y} too many."), (key - p, f"One {x} too few."), (key - q, f"One {y} too few.")],
             step=f"Write ${two(a, b, 'p', 'q')} = {t1}$ and ${two(a2, b2, 'p', 'q')} = {t2}$, then remove one letter.", trap="Keep track of which price is which before you add them up.", full=f"Solving the pair gives {usd(p)} for a {x} and {usd(q)} for a {y}. Then {n1} × {p} + {n2} × {q} = {num(key)}.", how="Solved the pair of equations, then checked every pair of whole-dollar prices.")


# ---- word problems ----
@gmat(f"{WORD}.rates", 3, "average speed is total distance over total time")
def there_and_back(r):
    a, b = r.choice([(a, b) for a in range(10, 76) for b in range(a + 4, 91) if 2 * a * b % (a + b) == 0])
    if r.random() < .5:
        a, b = b, a
    key = F(2 * a * b, a + b)
    d = F(lcm(a, b))
    total = d / a + d / b
    if key.denominator > 2:
        return None
    who, she, her = people(r)[0]
    how, unit = ("cycled", "kilometers") if max(a, b) <= 30 else ("drove", "miles")
    return Q(f"{who} {how} from home to a lake at an average speed of {a} {unit} per hour and came back by the same road at an average speed of {b} {unit} per hour. What was {her} average speed, in {unit} per hour, for the whole trip?", key, 2 * d / total, show=dec, ok=lambda v: F(v).denominator <= 2,
             wrong=[(F(a + b, 2), "Averages the two speeds. More time is spent at the slower one."), (F(a * b, a + b), "Leaves out the return distance."), (F(min(a, b)), "The slower speed."), (key + 1, "Close, but no right step leads to it."), (key - 1, "Close, but no right step leads to it."), (key + 2, "Close, but no right step leads to it."), (key - 2, "Close, but no right step leads to it."), (F(a + b), "Adds the speeds."), (F(abs(a - b)), "Subtracts the speeds."), (F(max(a, b)), "The faster speed.")],
             step=f"Pick an easy distance, {dec(d)} {unit} each way, and add up the times.", trap=f"The answer must be less than {dec(F(a + b, 2))}, the plain average, because the slower leg takes longer.",
             full=f"At {dec(d)} {unit} each way, the times are {dec(d / a)} and {dec(d / b)} hours. That is {dec(2 * d)} {unit} in {dec(total)} hours, or {dec(key)} per hour.", how="Used the formula, then checked with a real distance.")


@gmat(f"{WORD}.work", 3, "a helper joins partway")
def helper_joins(r):
    a, b, h = r.choice([6, 8, 9, 10, 12, 15, 18, 20, 24]), r.choice([4, 6, 8, 10, 12, 15, 18, 20, 24, 30]), r.choice([1, 2, 3, 4, 5])
    if h >= a - 1:
        return None
    rest = 1 - F(h, a)
    more = rest / (F(1, a) + F(1, b))
    if more.denominator != 1:
        return None
    done, t = F(0), F(0)
    while done < 1:
        done += (F(1, a) if t < h else F(1, a) + F(1, b)) / 4
        t += F(1, 4)
    total = r.random() < .5
    x, y, job = r.choice([("Machine A", "machine B", "fill an order"), ("The first crew", "a second crew", "clear a trail"), ("The old scanner", "a new scanner", "copy an archive")])
    return Q(f"{x} can {job} alone in {a} hours, and {y} can do it alone in {b} hours. {x} works alone for {plural(h, 'hour')}. Then {y} joins, and the two work together at these rates until the job is done. " + ("How many hours does the whole job take?" if total else "How many hours do they work together?"), h + more if total else more, t if total else t - h,
             wrong=[(more, "Only the time they work together."), (h + more, "The whole job, not only the time together."), (F(a * b, a + b), "Finds the time for the full job together from the start."), (a - h, "The time the first would need to finish alone."), (F(a + b, 2) - h, "Averages the two times."), (more + 1, "Close, but put it back into the question and it does not work."), (h + more + 1, "Close, but put it back into the question and it does not work."), (more - 1, "Close, but put it back into the question and it does not work."), (h + more + 2, "Close, but put it back into the question and it does not work."), (F(b) - h, "The time the second would need, less the head start."), (F(a, 2), "Assumes both work equally fast.")],
             step=f"After {plural(h, 'hour')}, {m(F(h, a))} of the job is done and {m(rest)} is left.", trap="The combined rate applies only to what is left, not to the whole job." + (" Then add the hours worked alone." if total else ""),
             full=f"Together they do ${fr(1, a)} + {fr(1, b)} = {num(F(1, a) + F(1, b))}$ of the job per hour. The {m(rest)} left takes {dec(more)} hours" + (f", so the whole job takes {h} + {dec(more)} = {dec(h + more)} hours." if total else "."), how="Worked out what was left, then checked in quarter-hour steps.")


@gmat(f"{WORD}.ratios", 3, "a ratio before and after a change")
def ratio_after_change(r):
    a, b, k = r.randrange(2, 9), r.randrange(2, 9), r.randrange(3, 16)
    add = r.randrange(2, 25)
    p, q = a * k + add, b * k
    g = gcd(p, q)
    if gcd(a, b) > 1 or p // g > 12 or q // g > 12 or (p // g, q // g) == (a, b):
        return None
    c_, d = p // g, q // g
    x, y, place = r.choice([("cats", "dogs", "at an animal shelter"), ("engineers", "analysts", "on a project"), ("ferns", "cacti", "in a greenhouse")])
    ks = only(t for t in range(1, 400) if (a * t + add) * d == b * t * c_)
    ask_y = r.random() < .5
    key = F(add * d, b * c_ - a * d) * (b if ask_y else a)
    return Q(f"The ratio of {x} to {y} {place} was {a} to {b}. After {add} more {x} were added, and no other change was made, the ratio became {c_} to {d}. How many {y if ask_y else x} were there before the change?", key, ks * (b if ask_y else a), ok=lambda v: F(v).denominator == 1,
             wrong=[(a * k, f"The number of {x} before."), (b * k, f"The number of {y}."), (p, f"The number of {x} after the change."), (k, "The size of one part, not the count."), ((a + b) * k, "The total before the change."), (key + (b if ask_y else a), "One part too many."), (key - (b if ask_y else a), "One part too few."), (add * (b if ask_y else a), f"Multiplies the ratio by {add}."), (p + q, "The total after the change."), (key + 2 * (b if ask_y else a), "Two parts too many.")],
             step=f"Call them ${a}k$ and ${b}k$. Then ${fr(f'{a}k + {add}', f'{b}k')} = {fr(c_, d)}$.", trap=f"The numbers in a ratio are parts, not counts. Adding {add} {x} does not add {add} to the {a}.", full=f"Cross multiply: ${d}({a}k + {add}) = {c_}({b}k)$, so ${a * d}k + {add * d} = {b * c_}k$ and $k = {k}$. There were {a * k} {x} and {b * k} {y}.", how="Solved for the size of a part, then checked by trying each size.")


@gmat(f"{WORD}.mixtures", 2, "balance two strengths")
def blend_two(r):
    lo, hi = r.choice([5, 10, 12, 15, 20, 25]), r.choice([35, 40, 45, 50, 60, 70])
    x, y = r.choice([10, 12, 15, 18, 20, 24, 30, 36, 40, 45]), r.choice([10, 12, 15, 18, 20, 24, 30, 36, 40, 45])
    mix = F(lo * x + hi * y, x + y)
    if x == y or mix.denominator != 1:
        return None
    a, b, thing = r.choice([("cream", "milk", "fat"), ("juice A", "juice B", "sugar"), ("alloy A", "alloy B", "tin")])
    key = F(x * (mix - lo), hi - mix)
    return Q(f"A {'dairy' if thing == 'fat' else 'plant'} mixes {x} kilograms of {b if thing == 'fat' else a} that is {lo} percent {thing} by weight with some {a if thing == 'fat' else b} that is {hi} percent {thing} by weight. The mixture is {dec(mix)} percent {thing} by weight. How many kilograms of the {hi} percent {a if thing == 'fat' else b} are used?", key, only(w for w in range(1, 600) if (lo * x + hi * w) == mix * (x + w)), ok=lambda v: F(v).denominator <= 2,
             wrong=[(F(x * (hi - mix), mix - lo), "Turns the balance upside down."), (x + y, "The weight of the whole mixture."), (F(x), "Assumes equal amounts."), (F(x * lo, hi), "Matches the amounts of the ingredient, not the balance."), (mix - lo, "Subtracts the percents and stops."), (key + 5, "Close, but put it back into the question and it does not work."), (key - 3 if key > 5 else None, "Close, but put it back into the question and it does not work."), (key * 2, "Doubles the amount."), (hi - mix, "Subtracts the percents and stops."), (F(x * mix, hi), "Takes the mixture's percent of the first amount.")],
             step=f"The mixture is {dec(mix - lo)} points above {lo} percent and {dec(hi - mix)} points below {hi} percent.", trap="The two weights go in the opposite order to those gaps. The mixture is closer to the one there is more of." if mix * 2 != lo + hi else "The mixture sits halfway, so the amounts match.",
             full=f"The gaps balance: {x} × {dec(mix - lo)} = $w$ × {dec(hi - mix)}, so $w = {dec(key)}$. Check: {dec(F(lo * x, 100))} + {dec(F(hi * y, 100))} = {dec(F(lo * x + hi * y, 100))} kilograms of {thing} in {x + y}.", how="Balanced the gaps, then checked by trying every whole weight.")


@gmat(f"{WORD}.interest", 3, "interest on interest")
def compound_extra(r):
    P, rate = r.choice([1000, 2000, 2500, 4000, 5000, 6000, 8000, 10000, 12000]), r.choice([3, 4, 5, 6, 8, 10])
    who, she, her = people(r)[0]
    key = F(P * rate * rate, 10000)
    simple = P + 2 * F(P * rate, 100)
    bal = F(P)
    for _ in range(2):
        bal += bal * rate / 100
    if key.denominator not in (1, 2, 4, 5, 10):
        return None
    return Q(f"{who} puts {usd(P)} in an account that pays {rate} percent interest a year, compounded annually. How much more will {she} have after 2 years than if the account paid {rate} percent simple annual interest?", key, bal - simple, show=usd,
             wrong=[(F(P * rate, 100), "One year of interest."), (2 * F(P * rate, 100), "Two years of simple interest."), (key * 2, "Counts the extra interest twice."), (bal - P, "All the compound interest, not the difference."), (key / 2, "Halves the extra interest."), (key * 10, "One decimal place off."), (F(P * rate, 100) + key, "The interest earned in the second year."), (F(P * rate * 2, 1000), "One decimal place off in the simple interest."), (key + rate, "Close, but no right step leads to it."), (key / 10 if (key / 10 * 100).denominator == 1 else None, "One decimal place off.")],
             step="The only difference is the interest that the first year's interest earns in the second year.", trap="You do not need both balances. Everything else is the same in the two accounts.", full=f"First-year interest: {rate} percent of {usd(P)} is {usd(F(P * rate, 100))}. In the second year that earns {rate} percent of {usd(F(P * rate, 100))}, which is {usd(key)}.", how="Took the interest on the first year's interest, then checked by computing both balances.")


@gmat(f"{WORD}.profit", 3, "markup, discount and profit in one line")
def markup_for_a_target(r):
    off, up = r.choice([10, 15, 20, 25, 30, 35, 40]), r.randrange(15, 125, 5)
    gain = F((100 + up) * (100 - off), 100) - 100
    if gain < 4 or gain.denominator != 1:
        return None
    gain = int(gain)
    key = F(100 * (100 + gain), 100 - off) - 100
    who = r.choice(["A furniture dealer", "A bike shop", "A jeweler", "A garden center"])
    return Q(f"{who} plans to sell an item at {off} percent off its marked price and still make a profit of {gain} percent on what the item cost. By what percent above cost should the item be marked?", key, only(u for u in range(1, 400) if F((100 + u) * (100 - off), 100) == 100 + gain), show=pct,
             wrong=[(F(off + gain), "Adds the discount and the profit."), (F(gain - off) if gain > off else None, "Subtracts the discount."), (F((100 + gain) * (100 + off), 100) - 100, f"Raises the target price by {off} percent. That is not the reverse of {off} percent off."), (key + 100, "The marked price as a percent of cost, not the amount above it."), (F(gain), "The profit, with no room for the discount."), (F(100 * gain, 100 - off), "Divides the profit alone by the share left."), (key + 5, "Close, but put it back into the question and it does not work."), (key - 5, "Close, but put it back into the question and it does not work."), (key + 10, "Close, but put it back into the question and it does not work.")],
             step=f"Let the cost be 100. The selling price must be {100 + gain}, and that is {100 - off} percent of the marked price.", trap=f"The {off} percent comes off the marked price, not the cost, so the percents cannot be added.", full=f"Marked price: {100 + gain} ÷ {dec(F(100 - off, 100))} = {dec(key + 100)}. That is {dec(key)} above a cost of 100, so {pct(key)}.", how="Worked back from the target price, then checked every whole percent.")


@gmat(f"{WORD}.profit", 2, "fixed cost and margin")
def break_even(r):
    fixed, cost, price = r.randrange(600, 6000, 100), r.randrange(4, 30), r.randrange(10, 60)
    goal = r.choice([0, 0, 300, 500, 900])
    if price - cost < 4 or (fixed + goal) % (price - cost):
        return None
    key = F(fixed + goal, price - cost)
    slow = next(n for n in range(1, 5000) if n * price - n * cost - fixed >= goal)
    thing = r.choice(["calendar", "candle", "T-shirt", "board game"])
    return Q(f"A small company spends {usd(fixed)} on a design and then {usd(cost)} to make each {thing}. It sells each {thing} for {usd(price)}. How many must it sell to " + ("cover all its costs exactly?" if not goal else f"make a profit of exactly {usd(goal)}?"), key, slow, ok=lambda v: F(v).denominator == 1 and v > 1,
             wrong=[(F(fixed + goal, price), f"Divides by the price and forgets the {usd(cost)} spent on each one."), (F(fixed + goal, cost), "Divides by the cost of making one."), (F(fixed + goal, price + cost), "Adds the cost to the price."), (F(fixed, price - cost), "Covers the costs but makes no profit."), (F(goal, price - cost), "Makes the profit but forgets the design cost."), (key + 1, "One too many."), (key - 1, "One too few."), (key + 10, "Close, but put it back into the question and it does not work."), (key - 10, "Close, but put it back into the question and it does not work."), ((fixed + goal) // price + 1, "Divides by the price and rounds up.")],
             step=f"Each sale leaves {usd(price)} − {usd(cost)} = {usd(price - cost)} toward the design cost{' and the profit' if goal else ''}.", trap="Divide by what is left from each sale, not by the full price.", full=f"The company needs {usd(fixed + goal)} from its sales after making each one. {usd(fixed + goal)} ÷ {usd(price - cost)} = {dec(key)}.", how="Divided by the margin, then checked by adding sales one at a time.")


# ---- counting, probability, statistics ----
@gmat(f"{COUNT}.counting", 3, "keep two apart")
def not_side_by_side(r):
    n = r.choice([5, 6, 7])
    apart = r.random() < .6
    x, y = people(r, 2)
    allw = factorial(n)
    tog = 2 * factorial(n - 1)
    slow = sum((abs(p.index(0) - p.index(1)) == 1) != apart for p in permutations(range(n))) if n < 7 else sum(1 for i in range(n) for j in range(n) if i != j and (abs(i - j) == 1) != apart) * factorial(n - 2)
    key = allw - tog if apart else tog
    who = r.choice(["speakers sit in a row on a stage", "runners line up for a photo", "actors stand in a line for a bow"])
    return Q(f"{words(n).capitalize()} {who}. Two of them, {x[0]} and {y[0]}, must {'not ' if apart else ''}be next to each other. In how many different orders can the {words(n)} be arranged?", key, slow,
             wrong=[(allw, "Counts every order and ignores the rule."), (tog, "Counts the orders in which they are together."), (allw - tog, "Counts the orders in which they are apart."), (factorial(n - 1), "Treats the two as one person but forgets that they can swap places."), (allw - factorial(n - 1), "Subtracts the pair in one order only."), (allw // 2, "Assumes half the orders work."), (factorial(n - 2), "Arranges only the other people."), (2 * factorial(n - 2), "Fixes the pair in one spot."), (factorial(n - 1) * 3, "Miscounts the places for the pair.")],
             step=f"Glue the two together: {n - 1}! orders, times 2 because they can swap. That is {tog}.", trap="The glued pair can stand in either order, so remember the factor of 2." if not apart else "It is easier to count the orders you do not want and subtract.",
             full=f"All orders: {n}! = {allw}. Together: 2 × {n - 1}! = {tog}." + (f" Apart: {allw} − {tog} = {key}." if apart else ""), how="Counted by gluing the pair, then checked against a full list of positions.")


@gmat(f"{COUNT}.counting", 2, "fill the most limited place first")
def codes(r):
    digits = sorted(r.sample(range(1, 10), r.choice([5, 6, 7])))
    k = r.choice([3, 4])
    rep = r.random() < .4
    odd = [d for d in digits if d % 2]
    want = r.choice(["odd", "even"])
    last = odd if want == "odd" else [d for d in digits if d % 2 == 0]
    n = len(digits)
    if len(last) in (0, 1, n):
        return None
    key = len(last) * (n ** (k - 1) if rep else perm(n - 1, k - 1))
    slow = sum(1 for t in product(digits, repeat=k) if t[-1] in last and (rep or len(set(t)) == k))
    return Q(f"How many {want} {words(k)}-digit numbers can be formed from the digits {join(digits)} if " + ("digits may be repeated?" if rep else "no digit is used more than once?"), key, slow,
             wrong=[(n**k if rep else perm(n, k), f"Counts all the numbers, not only the {want} ones."), ((n - len(last)) * (n ** (k - 1) if rep else perm(n - 1, k - 1)), f"Counts the {'even' if want == 'odd' else 'odd'} ones."), (len(last) * (perm(n - 1, k - 1) if rep else n ** (k - 1)), f"{'Does not allow' if rep else 'Allows'} repeated digits."), (perm(n - 1, k - 1), "Forgets the choices for the last digit."), (len(last) * perm(n, k - 1), "Does not take the last digit out of the choices for the others."), (len(last) ** k, f"Makes every digit {want}."), (F(n**k if rep else perm(n, k), 2), f"Assumes half of them are {want}."), (key + len(last), "Close, but no right step leads to it."), (len(last) * n * (k - 1), "Adds where it should multiply.")],
             step=f"Only the last digit decides {want} or not. There are {len(last)} choices for it.", trap="Fill the last place first. If you leave it to the end, the number of choices left for it depends on what came before." if not rep else "Repeats are allowed, so every other place keeps all its choices.",
             full=f"Last digit: {len(last)} choices ({join(last)}). The other {words(k - 1)} places: " + " × ".join(str(n if rep else n - 1 - i) for i in range(k - 1)) + f". Total: {key}.", how="Multiplied the choices, then checked by listing every number.")


@gmat(f"{COUNT}.probability", 3, "at least one means not none")
def at_least_one(r):
    ps = r.sample([F(1, 2), F(1, 3), F(2, 3), F(1, 4), F(3, 4), F(2, 5), F(3, 5), F(1, 5), F(1, 6)], 3)
    none = (1 - ps[0]) * (1 - ps[1]) * (1 - ps[2])
    key = 1 - none
    slow = F(0)
    for w in product([0, 1], repeat=3):
        if any(w):
            v = F(1)
            for p, k in zip(ps, w):
                v *= p if k else 1 - p
            slow += v
    three = ps[0] * ps[1] * ps[2]
    one = sum(ps[i] * (1 - ps[(i + 1) % 3]) * (1 - ps[(i + 2) % 3]) for i in range(3))
    A, B, C = people(r, 3)
    line = r.choice([(f"{A[0]}, {B[0]}, and {C[0]} each try to solve a puzzle on their own. Their probabilities of solving it are", "at least one of them solves it"), (f"{A[0]}, {B[0]}, and {C[0]} each take one free throw. Their probabilities of making it are", "at least one of them makes it")])
    return Q(f"{line[0]} {m(ps[0])}, {m(ps[1])}, and {m(ps[2])}, respectively, and the results are independent. What is the probability that {line[1]}?", key, slow, ok=lambda v: 0 < v < 1 and F(v).denominator <= 216,
             wrong=[(none, "The probability that none of them does."), (three, "The probability that all of them do."), (one, "The probability that exactly one does."), (1 - three, "One minus the probability that all of them do."), (max(ps), "The best single chance."), (sum(ps) if sum(ps) < 1 else sum(ps) / 3, "Adds the chances." if sum(ps) < 1 else "Averages the chances."), (key - three if key > three else None, "Leaves out the case where all three do."), (key - one if key > one else None, "Counts only two or three of them."), (1 - (1 - ps[0]) * (1 - ps[1]), "Leaves out the third person.")],
             step=f"Find the chance that nobody does: ${num(1 - ps[0])} \\times {num(1 - ps[1])} \\times {num(1 - ps[2])} = {num(none)}$.", trap="Adding the three chances counts the overlaps more than once, and can even pass 1.", full=f"The opposite of \"at least one\" is \"none\". So the probability is $1 - {num(none)} = {num(key)}$.", how="Subtracted from 1, then checked by adding all seven cases.")


@gmat(f"{COUNT}.probability", 2, "count the cases that work")
def pick_two_sets(r):
    a = sorted(r.sample(range(1, 13), r.choice([3, 4, 5])))
    b = sorted(r.sample(range(1, 13), r.choice([3, 4])))
    want = r.choice(["even", "odd", "over"])
    cut = r.randrange(10, 18)
    ok = {"even": lambda x, y: x * y % 2 == 0, "odd": lambda x, y: (x + y) % 2 == 1, "over": lambda x, y: x + y > cut}[want]
    n = len(a) * len(b)
    hit = sum(ok(x, y) for x in a for y in b)
    oa, ob = sum(x % 2 for x in a), sum(y % 2 for y in b)
    if want == "even":
        key = 1 - F(oa * ob, n)
    elif want == "odd":
        key = F(oa * (len(b) - ob) + (len(a) - oa) * ob, n)
    else:
        key = F(sum(sum(y > cut - x for y in b) for x in a), n)
    if hit in (0, n) or 0 in (oa, ob, len(a) - oa, len(b) - ob):
        return None
    text = {"even": "the product of the two numbers is even", "odd": "the sum of the two numbers is odd", "over": f"the sum of the two numbers is greater than {cut}"}[want]
    S = lambda xs: "\\{" + ", ".join(map(str, xs)) + "\\}"  # noqa: E731
    step = {"even": "The product is odd only when both numbers are odd. Count those and subtract.", "odd": "The sum is odd when one number is odd and the other is even.", "over": f"Take each number in $A$ and count the numbers in $B$ that bring the sum above {cut}."}[want]
    full = {"even": f"Both odd: {oa} × {ob} = {oa * ob} of the {n} pairs. The rest, {n - oa * ob}, have an even product.", "odd": f"Odd from $A$ and even from $B$: {oa} × {len(b) - ob}. Even from $A$ and odd from $B$: {len(a) - oa} × {ob}. That is {hit} of the {n} pairs.", "over": "Counting for each number in $A$: " + ", ".join(f"{x} gives {sum(x + y > cut for y in b)}" for x in a) + f". That is {hit} of the {n} pairs."}[want]
    return Q(f"Set $A$ is ${S(a)}$ and set $B$ is ${S(b)}$. One number is chosen at random from each set. What is the probability that {text}?", key, F(hit, n), ok=lambda v: 0 < v < 1,
             wrong=[(1 - key, "The probability that it does not happen."), (F(oa * ob, n), "The probability that both are odd."), (F(1, 2), "Assumes both outcomes are equally likely."), (F(hit + 1, n), "Counts one pair too many."), (F(hit - 1, n), "Counts one pair too few."), (F(hit, len(a) + len(b)) if hit < len(a) + len(b) else None, "Divides by the number of numbers, not the number of pairs."), (F(oa * (len(b) - ob), n), "Counts only one of the two ways."), (F(hit + 2, n), "Counts two pairs too many."), (F(hit - 2, n), "Counts two pairs too few.")],
             step=step, trap=f"There are {len(a)} × {len(b)} = {n} equally likely pairs. Do not add the sizes of the sets.", full=f"{full} The probability is {m(key)}.", how="Counted by cases, then checked by listing every pair.")


@gmat(f"{COUNT}.statistics", 3, "push the others down to raise one")
def greatest_possible(r):
    n, low = r.choice([4, 5, 6, 7]), r.randrange(2, 20)
    avg = low + r.randrange(4, 15)
    diff = r.random() < .6
    s = n * avg
    rest = sum(low + i for i in range(n - 1)) if diff else low * (n - 1)
    key = s - rest
    slow = max(s - sum(t) for t in _small(low, n - 1, diff))
    unit = r.choice(["kilograms", "seconds", "students"])
    unit_line = {"kilograms": f"The weights, in kilograms, of {words(n)} crates are {'different ' if diff else ''}integers", "seconds": f"The scores of {words(n)} divers are {'different ' if diff else ''}integers", "students": f"The sizes of {words(n)} classes at a school are {'different ' if diff else ''}integers"}[unit]
    return Q(f"{unit_line}. Their average (arithmetic mean) is {avg}, and the least of them is {low}. What is the greatest possible value of the largest one?", key, slow,
             wrong=[(s - low * (n - 1), "Lets the small ones repeat, but they must all be different." if diff else ""), (s - sum(low + i for i in range(n - 1)), "Makes the small ones all different, which the question does not require." if not diff else ""), (2 * avg - low, "Balances the least value and ignores the others."), (s - low, "Takes away only the smallest one."), (avg + n - 1, "Spreads the values evenly around the average."), (s - avg * (n - 2) - low, "Leaves the others at the average."), (key + 1, "One too many."), (key - 1, "One too few."), (s, "The total of them all."), (key + n - 1, "Close, but no right step leads to it.")],
             step=f"The total is {n} × {avg} = {s}. To make one as large as possible, make the others as small as the rules allow.", trap=("The integers are all different, so the small ones cannot all be " + str(low) + "." if diff else f"Nothing says the integers are different, so all the others can be {low}."), full=f"The smallest the other {words(n - 1)} can be: {' + '.join(str(low + i if diff else low) for i in range(n - 1))} = {rest}. The largest is then {s} − {rest} = {key}.", how="Used the smallest allowed values, then checked by searching nearby lists.")


def _small(low, k, diff):
    span = range(low, low + k + 2)
    return [t for t in product(span, repeat=k) if t[0] == low and all((x < y if diff else x <= y) for x, y in zip(t, t[1:]))]
