"""GMAT Data Insights templates: Data Sufficiency, Two-Part Analysis, tables and graphs. Every sufficiency answer is a search."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import product
from math import gcd

from smudge.quant.kit import Q, dec, ds, join, m, num, only, template, two, usd

gmat = partial(template, "gmat")
DS, TPA = "di.data_sufficiency", "di.two_part"
WHY = {"A": "Statement (1) settles it, but statement (2) does not.", "B": "Statement (2) settles it, but statement (1) does not.", "C": "Neither one settles it alone. Together they do.", "D": "Each statement settles it alone.", "E": "Even together they leave more than one answer."}


def letter(one: bool, two_: bool, both: bool) -> str:
    return "D" if one and two_ else "A" if one else "B" if two_ else "C" if both else "E"


def searched(cases, ask, s1, s2) -> str:
    """The answer found by trying every case. The statements must be able to be true together."""
    a, b, ab = ({ask(x) for x in cases if s(x)} for s in (s1, s2, lambda x: s1(x) and s2(x)))
    if not ab:
        return "impossible"
    return letter(len(a) == 1, len(b) == 1, len(ab) == 1)


def sufficiency(question, st1, st2, key, check, step, trap, full, how):
    if check == "impossible":
        return None
    return Q(ds(question, st1, st2), key, check, kind="ds", step=step, trap=trap, full=full, how=how, wrong=[(k, f"{WHY[k]} That is not the case here.") for k in "ABCDE"])


@gmat(f"{DS}.algebra", 2, "count equations, then check they are different")
def ds_sum_of_two(r):
    x, y = r.randrange(-9, 14), r.randrange(-9, 14)
    k, a, b = r.randrange(2, 6), r.randrange(2, 8), r.randrange(2, 8)
    if a == b or x == y:
        return None
    eq = lambda p, q: (p, q, p * x + q * y)  # noqa: E731
    pool = {"sum": eq(k, k), "other": eq(a, b), "copy": eq(a * k, b * k), "third": eq(b, a + 1 if a + 1 != b else a + 2)}
    s, t = r.choice([("sum", "other"), ("other", "copy"), ("other", "third"), ("other", "sum"), ("third", "other"), ("copy", "other"), ("other", "copy")])
    e1, e2 = pool[s], pool[t]
    alone = lambda e: e[0] == e[1]  # noqa: E731
    key = letter(alone(e1), alone(e2), e1[0] * e2[1] != e1[1] * e2[0] or alone(e1))
    grid = [(F(i, 2), F(j, 2)) for i in range(-80, 81) for j in range(-80, 81)]
    fits = lambda e: (lambda v: e[0] * v[0] + e[1] * v[1] == e[2])  # noqa: E731
    line = lambda e: f"${two(e[0], e[1])} = {num(e[2])}$"  # noqa: E731
    say = {"A": f"Statement (1) divides by {k} to give $x + y = {num(x + y)}$. Statement (2) allows many pairs with different sums.", "B": f"Statement (2) divides by {k} to give $x + y = {num(x + y)}$. Statement (1) allows many pairs with different sums.", "C": "Each statement alone allows many pairs. The two equations are different lines, so together they fix $x$ and $y$.", "E": f"One statement is {k} times the other, so together they say no more than one of them does."}
    return sufficiency("What is the value of $x + y$?", line(e1), line(e2), key, searched(grid, lambda v: v[0] + v[1], fits(e1), fits(e2)),
                       "Ask whether a statement can be turned into $x + y$ directly.", "Two equations are not always enough, and one equation is not always too few. Check whether they say different things.", say[key], "Compared the equations, then checked every pair of half-integers from -40 to 40.")


PARITY = [("$a + b$ is odd.", lambda a, b: (a + b) % 2 == 1), ("$a$ is even.", lambda a, b: a % 2 == 0), ("$b$ is odd.", lambda a, b: b % 2 == 1), ("$a + b$ is even.", lambda a, b: (a + b) % 2 == 0), ("$3a + 2b$ is odd.", lambda a, b: (3 * a + 2 * b) % 2 == 1), ("$a^2b$ is odd.", lambda a, b: a * a * b % 2 == 1), ("$a - 2b$ is even.", lambda a, b: (a - 2 * b) % 2 == 0), ("$b^2 + b$ is even.", lambda a, b: True)]


@gmat(f"{DS}.number_properties", 3, "odd and even with yes-or-no questions")
def ds_is_it_even(r):
    (t1, f1), (t2, f2) = r.sample(PARITY, 2)
    ask, g = r.choice([("Is $ab$ even?", lambda a, b: a * b % 2 == 0), ("Is $a$ even?", lambda a, b: a % 2 == 0), ("Is $a + b$ even?", lambda a, b: (a + b) % 2 == 0), ("Is $a(b + 1)$ even?", lambda a, b: a * (b + 1) % 2 == 0)])
    if any(t.split(" is ")[0] == ask[3:].split(" even")[0] for t in (t1, t2)):  # it would only repeat the question
        return None
    four = list(product([0, 1], repeat=2))
    key = searched(four, lambda v: g(*v), lambda v: f1(*v), lambda v: f2(*v))
    n = {k: {g(*v) for v in four if k(v)} for k in (lambda v: f1(*v), lambda v: f2(*v), lambda v: f1(*v) and f2(*v))}
    res = ["always yes" if s == {True} else "always no" if s == {False} else "sometimes yes, sometimes no" for s in n.values()]
    return sufficiency(f"If $a$ and $b$ are integers, {ask[0].lower() + ask[1:]}", t1, t2, key, searched(list(product(range(-7, 8), repeat=2)), lambda v: g(*v), lambda v: f1(*v), lambda v: f2(*v)),
                       "Only four cases matter: each of $a$ and $b$ is odd or even.", "A firm \"no\" answers the question just as well as a firm \"yes\".", f"With (1) the answer is {res[0]}. With (2) it is {res[1]}." + ("" if key in "ABD" else f" With both it is {res[2]}."), "Checked the four odd and even cases, then every pair of integers from -7 to 7.")


@gmat(f"{DS}.word_problems", 3, "a ratio plus one more fact")
def ds_ratio_and_a_fact(r):
    a, b, k = r.randrange(2, 8), r.randrange(2, 9), r.randrange(3, 9)
    if gcd(a, b) > 1 or a == b:
        return None
    A, B = a * k, b * k
    x, y, where = r.choice([("violinists", "cellists", "an orchestra"), ("trucks", "vans", "a depot"), ("poets", "novelists", "a writing workshop")])
    s, w = a + b, r.choice([0, 1, 2])
    lo, hi = s * k - r.randrange(1, s), s * k + r.randrange(1, s) + (s if w == 0 else 0)
    ratio = (f"The ratio of {x} to {y} is {a} to {b}.", lambda v: v[0] * b == v[1] * a, False)
    fact = [(f"The total number of {x} and {y} is between {lo} and {hi}, inclusive.", lambda v: lo <= sum(v) <= hi, False), (f"There are {abs(A - B)} more {x if A > B else y} than {y if A > B else x}.", lambda v: v[0] - v[1] == A - B, False), (f"If {b} more {y} joined, the ratio of {x} to {y} would be {a * k} to {b * (k + 1)}.", lambda v: v[0] * b * (k + 1) == a * k * (v[1] + b), False)][w]
    both = [sum(1 for t in range(1, 400) if lo <= s * t <= hi) == 1, True, True][w]
    flip = r.random() < .5
    one, two_ = (fact, ratio) if flip else (ratio, fact)
    cases = [(i, j) for i in range(1, 181) for j in range(1, 181)]
    multiples = [s * t for t in range(1, 400) if lo <= s * t <= hi]
    tail = [f"The total must be a multiple of {s}. Between {lo} and {hi} " + (f"the only one is {multiples[0]}, so there are {A} {x}." if both else f"there is more than one: {join(multiples)}."), f"The difference is {abs(a - b)} part{'s' if abs(a - b) > 1 else ''}, so one part is {k} and there are {A} {x}.", f"The ratio gives ${a}t$ and ${b}t$. The second fact then allows only $t = {k}$, so there are {A} {x}."][w]
    return sufficiency(f"How many {x} are in {where} that has at least one {x[:-1]} and one {y[:-1]}?", one[0], two_[0], letter(False, False, both), searched(cases, lambda v: v[0], one[1], two_[1]),
                       f"A ratio alone never gives a count. It only says the total is a multiple of {s}.", "The numbers of people or things must be whole. That can turn a range into a single answer.", f"Neither statement alone fixes the number. Together: {tail}", "Used multiples of the ratio, then checked every pair of counts up to 180.")


@gmat(f"{DS}.word_problems", 2, "a percent change needs a ratio, not amounts")
def ds_percent_change(r):
    last, p = r.randrange(200, 900, 100), r.choice([10, 20, 25, 30, 40, 50])
    now = last + last * p // 100
    what = r.choice(["revenue", "budget", "payroll"])
    pool = [(f"This year's {what} was {dec(F(100 + p, 100))} times last year's.", lambda v: v[1] * 100 == v[0] * (100 + p), True), (f"This year's {what} was {usd((now - last) * 1000)} greater than last year's.", lambda v: v[1] - v[0] == now - last, False), (f"Last year's {what} was {usd(last * 1000)}.", lambda v: v[0] == last, False), (f"This year's {what} was {usd(now * 1000)}.", lambda v: v[1] == now, False), (f"Last year's {what} was {m(F(100, 100 + p))} of this year's.", lambda v: v[0] * (100 + p) == 100 * v[1], True)]
    s1, s2 = r.sample(pool, 2)
    key = letter(s1[2], s2[2], True)
    cases = [(i, j) for i in range(10, 1500, 10) for j in range(10, 1500, 10)]
    good = [f"({i})" for i, s in ((1, s1), (2, s2)) if s[2]]
    return sufficiency(f"By what percent did a company's {what} increase from last year to this year?", s1[0], s2[0], key, searched(cases, lambda v: F(v[1] - v[0], v[0]), s1[1], s2[1]),
                       "Percent change depends only on the ratio of the two amounts.", "A dollar increase alone says nothing about the percent. You need something to compare it with.", (f"Statement {' and statement '.join(good)} {'each give' if len(good) > 1 else 'gives'} the ratio, so the increase is {p}%." + ("" if len(good) > 1 else " The other statement gives one amount or a difference, which is not enough.") if good else f"Each statement gives one number. Together they give both years, {usd(last * 1000)} and {usd(now * 1000)}, so the increase is {p}%."), "Looked for the ratio, then checked a grid of possible amounts.")


@gmat(f"{DS}.number_properties", 3, "list what each statement allows")
def ds_which_integer(r):
    n, top = r.randrange(6, 60), 60
    d1, d2 = r.choice([4, 5, 6, 7, 8, 9]), r.choice([5, 7, 9, 10, 11, 12])
    lo = n - r.randrange(1, 9)
    hi = min(n + r.randrange(1, 9), top)
    facts = [(f"When $n$ is divided by {d1}, the remainder is {n % d1}.", set(range(n % d1 or d1, top, d1))), (f"When $n$ is divided by {d2}, the remainder is {n % d2}.", set(range(n % d2 or d2, top, d2))), (f"$n$ is greater than {lo} and less than {hi + 1}.", set(range(lo + 1, min(hi + 1, top)))), (f"The sum of the digits of $n$ is {n // 10 + n % 10}.", {t * 10 + n // 10 + n % 10 - t for t in range(0, 6) if 0 <= n // 10 + n % 10 - t <= 9} - {0})]
    i, j = r.sample(range(4), 2)
    tests = [lambda v: v % d1 == n % d1, lambda v: v % d2 == n % d2, lambda v: lo < v <= hi, lambda v: sum(map(int, str(v))) == n // 10 + n % 10]
    (t1, s1), (t2, s2) = facts[i], facts[j]
    if d1 == d2:
        return None
    key = letter(len(s1) == 1, len(s2) == 1, len(s1 & s2) == 1)
    show = lambda s: ", ".join(map(str, sorted(s)[:9])) + (", …" if len(s) > 9 else "")  # noqa: E731
    return sufficiency(f"If $n$ is a positive integer less than {top}, what is the value of $n$?", t1, t2, key, searched(range(1, top), lambda v: v, tests[i], tests[j]),
                       "List the values each statement allows, then see which lists have one number or share exactly one.", "Do not stop when the lists share a number. Make sure they share only one.", f"(1) allows {show(s1)}. (2) allows {show(s2)}. Both allow {show(s1 & s2)}.", "Built both lists, then tested every integer in the range.")


@gmat(f"{TPA}.algebra", 3, "two unknowns, one table")
def tpa_two_rates(r):
    slow, gap, hrs = r.randrange(12, 60, 4), r.randrange(6, 30, 2), r.choice([3, 4, 5, 6, 8])
    fast = slow + gap
    vol = hrs * (slow + fast)
    opts = sorted({slow, fast, fast + gap, slow - gap if slow > gap else slow + 1, (slow + fast) // 2, slow + fast, gap})
    if len(opts) < 6:
        return None
    opts = opts[:6] if fast in opts[:6] else opts[-6:]
    ids = "ABCDEF"
    fits = only((i, j) for i in opts for j in opts if j - i == gap and hrs * (i + j) == vol)
    s = F(F(vol, hrs) - gap, 2)
    if s not in opts or len(opts) != 6:
        return None
    pick = lambda u, v: {"slow": ids[opts.index(u)], "fast": ids[opts.index(v)]}  # noqa: E731
    return Q(f"Two pumps fill an empty tank that holds {vol:,} liters in {hrs} hours when both run at their own constant rates. One pump moves {gap} liters an hour more than the other.\n\nSelect the rate of the slower pump and the rate of the faster pump, in liters per hour. Make only two selections, one for each pump.", pick(int(s), int(s) + gap), pick(*fits), kind="grid",
             response={"slots": [{"id": "slow", "label": "Slower pump"}, {"id": "fast", "label": "Faster pump"}], "columns": [{"id": ids[i], "text": str(v)} for i, v in enumerate(opts)]},
             step=f"Together they move {vol:,} ÷ {hrs} = {slow + fast} liters an hour, and the rates differ by {gap}.", trap=f"{slow + fast} is the combined rate, not either pump's own.", full=f"Take the extra {gap} away: {slow + fast} − {gap} = {2 * slow}, and half of that is {slow}. The faster pump moves {slow} + {gap} = {fast}.", how="Solved for the slower rate, then checked every pair of choices.")


@gmat("di.table_analysis", 2, "true or false from a table")
def table_true_or_false(r):
    want, first = r.randrange(8), r.randrange(3)                    # the pattern first, so false, false, false is no likelier than the rest
    for _ in range(400):
        if (q := _hotels(r, first)) and sum(q.key[s] == "T" and 1 << k for k, s in enumerate("abc")) == want:
            return q
    return None


def _hotels(r, first):
    names = r.sample(["Alder", "Birch", "Cedar", "Elm", "Hazel", "Maple", "Rowan"], 5)
    rows = [[n, r.randrange(20, 95), r.randrange(110, 480, 10), r.randrange(30, 50) / 10] for n in names]
    beds, cost, rate = ([x[i] for x in rows] for i in (1, 2, 3))
    if len(set(cost)) < 5 or len(set(rate)) < 5 or len(set(beds)) < 5:
        return None
    cut = r.randrange(200, 400, 50)
    med = sorted(beds)[2]
    k = names[r.randrange(5)]
    v = beds[names.index(k)]
    says, f, g, sign = (("The hotel with the highest price also has the highest rating.", 2, 3, 1), ("The hotel with the lowest price also has the lowest rating.", 2, 3, -1),
                        ("The hotel with the most rooms also has the highest price.", 1, 2, 1))[first]
    end = max if sign > 0 else min
    st = [(says, rows[[x[f] for x in rows].index(end(x[f] for x in rows))][g] == end(x[g] for x in rows), sorted(rows, key=lambda x: -sign * x[f])[0][0] == sorted(rows, key=lambda x: -sign * x[g])[0][0]),
          (f"More than half of the hotels charge over {usd(cut)}.", sum(p > cut for p in cost) > F(5, 2), sorted(cost)[2] > cut), (f"{k} has more rooms than the median hotel.", v > med, sum(b < v for b in beds) >= 3)]
    ids = "abc"
    T = lambda i: {s: "T" if x[i] else "F" for s, x in zip(ids, st)}  # noqa: E731
    return Q("The table gives the number of rooms, the price of one night, and the average guest rating (out of 5) for five hotels.\n\nFor each statement, select True if the table shows it is true. Otherwise select False.", T(1), T(2), kind="grid",
             figure={"kind": "table", "columns": ["Hotel", "Rooms", "Price ($)", "Rating"], "rows": rows}, response={"slots": [{"id": s, "label": x[0]} for s, x in zip(ids, st)], "columns": [{"id": "T", "text": "True"}, {"id": "F", "text": "False"}]},
             step="Sort by one column at a time.", trap="The median of five is the 3rd value after you put them in order, not the middle row of the table.", full=f"{sorted(rows, key=lambda x: -sign * x[f])[0][0]} is first for the first part of the statement, and {sorted(rows, key=lambda x: -sign * x[g])[0][0]} for the second. Over {usd(cut)}: {sum(p > cut for p in cost)} of 5. Rooms in order: {', '.join(map(str, sorted(beds)))}, so the median is {med}, and {k} has {v}.", how="Read each column, then checked by sorting it another way.")


@gmat("di.graphics.bars_lines", 2, "complete two statements from a chart")
def graph_two_blanks(r):
    q = ["Q1", "Q2", "Q3", "Q4"]
    a, b = [r.randrange(20, 90, 10) for _ in q], [r.randrange(20, 90, 10) for _ in q]
    gap = [abs(x - y) for x, y in zip(a, b)]
    if gap.count(max(gap)) > 1 or sum(a) == sum(b):
        return None
    i = r.randrange(3)
    ch = F(a[i + 1] - a[i], a[i]) * 100
    if ch.denominator != 1 or ch == 0:
        return None
    new = F(a[i + 1] - a[i], a[i + 1]) * 100                       # divided by where it ended
    slips = [F(a[i + 1] - a[i]), -ch, *([new] if new.denominator == 1 else []), *([F(a[i + 1], a[i]) * 100] if ch > 0 else [100 + ch]), ch + 25, ch - 25]
    opts = sorted([ch, *[x for x in dict.fromkeys(slips) if x not in (0, ch) and x > -100][:3]])
    if ch not in opts or len(opts) < 3:
        return None
    A, B = r.choice([("Harbor", "Midtown"), ("East", "West"), ("Online", "In store")])
    best = max(range(4), key=lambda k: gap[k])
    second = sorted(range(4), key=lambda k: -max(a[k] - b[k], b[k] - a[k]))[0]
    ratio = F(a[i + 1], a[i]) * 100 - 100
    t = lambda v: f"{num(abs(v))}% {'increase' if v > 0 else 'decrease'}"  # noqa: E731
    return Q(f"The chart shows the number of orders, in thousands, at two branches of a company in each quarter of one year.\n\nThe quarter with the greatest difference between the two branches was {{{{i}}}}.\n\nFrom {q[i]} to {q[i + 1]}, the number of {A} orders had a {{{{ii}}}}.", {"i": "ABCD"[best], "ii": "ABCD"[opts.index(ch)]}, {"i": "ABCD"[second], "ii": "ABCD"[opts.index(ratio)]}, kind="blanks",
             figure={"kind": "chart", "type": "bar", "categories": q, "series": [{"name": A, "data": a}, {"name": B, "data": b}], "y": {"min": 0, "step": 10, "label": "Orders (thousands)"}},
             response={"slots": [{"id": "i", "choices": [{"id": "ABCD"[k], "text": v} for k, v in enumerate(q)]}, {"id": "ii", "choices": [{"id": "ABCD"[k], "text": t(v)} for k, v in enumerate(opts)]}]},
             step="For the first blank compare the gaps between bars. For the second, divide the change by where it started.", trap=f"The change in thousands, {num(abs(a[i + 1] - a[i]))}, is not the percent change.", full=f"Gaps: {', '.join(f'{x} {g}' for x, g in zip(q, gap))}. {A} went from {a[i]} to {a[i + 1]}, and {num(abs(a[i + 1] - a[i]))} ÷ {a[i]} is a {t(ch)}.", how="Read the bars, then checked by sorting the gaps and using the ratio.")
