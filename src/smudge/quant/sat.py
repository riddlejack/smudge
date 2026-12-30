"""SAT Math templates: Algebra and Advanced Math. Four choices or a typed answer."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from math import gcd, isqrt

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, par, poly, pw, root, same, signed, template, two, usd

sat = partial(template, "sat")
ALG, ADV = "math.algebra", "math.advanced_math"


def differ(f, rows, at=(2, 3, 5, 7, F(1, 2), -3, 11)):
    """The rows [(text, function, why)] that really are different from f, as wrong answers."""
    return [(t, why) for t, g, why in rows if not same(f, g, at)]


# ---- algebra ----
@sat(f"{ALG}.linear_one", 1, "solve a linear equation")
def distribute_and_solve(r):
    a, b, d, x = r.randrange(2, 9), r.choice([-7, -5, -4, -3, -2, 2, 3, 4, 5, 6]), r.randrange(2, 9), F(r.randrange(1, 40), r.choice([1, 2, 4, 5]))
    if a == d:
        return None
    e = a * (x + b) - d * x
    if e.denominator != 1 or e == 0:
        return None
    return Q(f"${a}({lin(1, b)}) = {lin(d, e)}$\n\nWhat value of $x$ is the solution to the given equation?", (e - a * b) / (a - d), only(F(n, 20) for n in range(-400, 1000) if a * (F(n, 20) + b) == d * F(n, 20) + e), kind="number",
             step=f"Multiply out the left side: ${lin(a, a * b)} = {lin(d, e)}$.", trap=f"The {a} multiplies both terms in the parentheses, not only the $x$.", full=f"Collect the $x$ terms on one side: ${lin(a - d, 0)} = {num(e - a * b)}$. So $x = {num(x)}$.", how="Solved the equation, then checked by trying values in steps of 0.05.")


@sat(f"{ALG}.linear_one", 3, "when a linear equation has no solution")
def no_solution(r):
    a, b, c, d = r.randrange(2, 8), r.randrange(1, 10), r.randrange(2, 9), r.randrange(1, 20)
    if a * b == d or a == c:
        return None
    key = F(a * c, 1)
    # a(cx + b) = kx + d
    ks = only(k for k in range(-100, 101) if a * c - k == 0 and a * b != d)
    return Q(f"${a}({lin(c, b)}) = kx + {d}$\n\nIn the given equation, $k$ is a constant. The equation has no solution. What is the value of $k$?", key, ks, kind="number" if r.random() < .4 else "one",
             wrong=[(c, f"The coefficient before multiplying by {a}."), (a, "The number outside the parentheses."), (a + c, "Adds where it should multiply."), (d - a * b, "Matches the constants, not the $x$ terms."), (a * b, "The constant term on the left."), (d, "The constant on the right."), (F(a * c, 2), "Halves the coefficient."), (a * c + b, "Adds the constant to the coefficient."), (a * (b + c), f"Multiplies {a} by the sum of the numbers inside.")],
             step=f"Multiply out: ${lin(a * c, a * b)} = kx + {d}$. The $x$ terms must match exactly.", trap="No solution means the same slope and different constants. If the constants matched too, every number would work.", full=f"With $k = {a * c}$ the $x$ terms cancel and leave {a * b} = {d}, which is never true. Any other $k$ gives one solution.", how="Matched the coefficients, then checked every whole number from -100 to 100.")


@sat(f"{ALG}.linear_two", 2, "say what a number in a model means")
def what_the_number_means(r):
    fixed, rate = r.randrange(20, 95, 5), r.randrange(12, 60)
    who, var, unit, thing, per = r.choice([("a plumber charges for a visit that lasts $h$ hours", "h", "hour", "visit", "The charge"), ("a studio charges to rent a camera for $d$ days", "d", "day", "rental", "The charge"), ("a caterer charges for a lunch with $g$ guests", "g", "guest", "lunch", "The charge")])
    if fixed == rate:
        return None
    about = r.choice(["rate", "fixed"])
    n = rate if about == "rate" else fixed
    good = f"The charge goes up by {usd(rate)} for each additional {unit}." if about == "rate" else f"There is a charge of {usd(fixed)} that does not depend on the number of {unit}s."
    cost = lambda k: rate * k + fixed  # noqa: E731
    rows = [(f"The charge goes up by {usd(n)} for each additional {unit}.", cost(5) - cost(4) == n, f"The number that multiplies ${var}$ does that, and it is {rate}."), (f"There is a charge of {usd(n)} that does not depend on the number of {unit}s.", cost(0) == n, f"The number that stands alone does that, and it is {fixed}."), (f"The total charge for one {unit} is {usd(n)}.", cost(1) == n, f"The total for one {unit} is {rate} + {fixed} = {rate + fixed} dollars."), (f"The greatest possible charge is {usd(n)}.", False, "The charge keeps growing, so it has no greatest value here."), (f"The {thing} lasts {n} {unit}s." if unit != "guest" else f"The lunch has {n} guests.", False, f"The number of {unit}s is ${var}$, which can change.")]
    return Q(f"The equation $C = {rate}{var} + {fixed}$ gives the amount $C$, in dollars, that {who}. What is the best interpretation of {n} in this context?", good, only(t for t, ok, _ in rows if ok), wrong=[(t, why) for t, ok, why in rows if not ok],
             step=f"See what changes when ${var}$ goes up by 1: $C$ goes up by {rate}.", trap="Units settle it. The number that multiplies a variable is always an amount per one of something.", full=f"In $C = {rate}{var} + {fixed}$, {rate} is added once for every {unit}, and {fixed} is there even when ${var} = 0$. So {n} means: {good[0].lower() + good[1:]}", how="Read the terms, then checked each choice against the equation's own values.")


@sat(f"{ALG}.linear_two", 1, "turn a sentence into an equation")
def write_the_equation(r):
    a, b, n1, n2 = r.randrange(3, 15), r.randrange(3, 15), r.randrange(4, 20), r.randrange(4, 20)
    if a == b or n1 == n2:
        return None
    t = a * n1 + b * n2
    x, y, line = r.choice([("adult tickets", "child tickets", f"A theater sold $x$ adult tickets at {usd(a)} each and $y$ child tickets at {usd(b)} each, for a total of {usd(t)}."), ("minutes biking", "minutes rowing", f"Biking burns {a} calories a minute and rowing burns {b} calories a minute. Someone biked for $x$ minutes and rowed for $y$ minutes and burned {t} calories."), ("short beams", "long beams", f"A builder laid $x$ short beams, each {a} feet long, and $y$ long beams, each {b} feet long, for a total length of {t} feet.")])
    rows = [(f"${two(a, b)} = {t}$", lambda i, j: a * i + b * j == t, ""), (f"${two(b, a)} = {t}$", lambda i, j: b * i + a * j == t, f"Swaps the {a} and the {b}."), (f"$x + y = {t}$", lambda i, j: i + j == t, "Adds the counts and leaves out the amount for each."), (f"${a + b}(x + y) = {t}$", lambda i, j: (a + b) * (i + j) == t, f"Gives every one the combined amount, {a + b}."), (f"${fr('x', a)} + {fr('y', b)} = {t}$", lambda i, j: F(i, a) + F(j, b) == t, "Divides by the amount for each instead of multiplying."), (f"${a * b}xy = {t}$", lambda i, j: a * b * i * j == t, "Multiplies the two parts instead of adding them.")]
    return Q(f"{line} Which equation represents this situation?", rows[0][0], only(t_ for t_, f, _ in rows if f(n1, n2)), wrong=[(t_, w) for t_, _, w in rows[1:]],
             step=f"Multiply each count by its own amount: ${a}x$ and ${b}y$.", trap=f"Check which variable goes with which number. ${two(b, a)}$ swaps them.", full=f"The $x$ {x} account for ${a}x$ and the $y$ {y} for ${b}y$. Together they make {t}, so ${two(a, b)} = {t}$.", how=f"Built the equation, then checked every choice with a pair that fits, x = {n1} and y = {n2}.")


@sat(f"{ALG}.linear_functions", 2, "find a linear rule from a table")
def rule_from_table(r):
    k, b, x0, gap = r.choice([-6, -5, -4, -3, 3, 4, 5, 6, 7, F(1, 2), F(3, 2), F(-1, 2)]), r.randrange(-12, 25), r.randrange(-3, 4), r.choice([2, 3, 4])
    xs = [x0 + gap * i for i in range(4)]
    ys = [k * x + b for x in xs]
    if any(F(y).denominator > 1 for y in ys) or not b or 0 in xs:
        return None
    s = (ys[1] - ys[0]) / F(gap)
    b2 = ys[2] - s * xs[2]
    f = lambda x: k * x + b  # noqa: E731
    fx = lambda a_, b_: f"$f(x) = {lin(a_, b_)}$"  # noqa: E731
    return Q("The table shows four values of $x$ and their corresponding values of $f(x)$ for the linear function $f$. Which equation defines $f$?", fx(s, b2), only(t for t in {fx(k, b), fx(k, ys[0]), fx(k * gap, b), fx(-k, b), fx(1 / F(k), b)} if t == fx(k, b)),
             wrong=differ(f, [(fx(k, ys[0]), lambda x: k * x + ys[0], "Uses the first value in the table as the constant. That would be the value at $x = 0$."), (fx(k * gap, b), lambda x: k * gap * x + b, f"The values change by {num(abs(k * gap))} from row to row, but $x$ moves {gap} at a time."), (fx(-k, b), lambda x: -k * x + b, "Has the slope going the wrong way."), (fx(k * gap, ys[0]), lambda x: k * gap * x + ys[0], "Uses the change between rows as the slope and the first value as the constant."), (fx(b, k), lambda x: b * x + k, "Swaps the slope and the constant.")]),
             figure={"kind": "table", "columns": ["x", "f(x)"], "rows": [[x, int(y)] for x, y in zip(xs, ys)]}, step=f"$f(x)$ changes by ${num(k * gap)}$ while $x$ changes by {gap}, so the slope is ${num(k)}$.", trap="Look at how far $x$ moves between rows before you call the change in $f(x)$ the slope.", full=f"With slope ${num(k)}$, use a row: ${num(ys[0])} = {num(k)}({num(xs[0])}) + b$ gives $b = {num(b)}$.", how="Found the rule from two rows, then checked it on the others.")


@sat(f"{ALG}.linear_functions", 2, "read slope and intercept from a graph")
def line_on_a_graph(r):
    p, q = r.choice([(1, 2), (2, 1), (3, 1), (1, 3), (2, 3), (3, 2), (3, 4)])
    k, b = F(p * r.choice([1, -1]), q), r.choice([-4, -3, -2, 1, 2, 3, 4])
    x2 = q if abs(b + k * q) <= 6 else -q
    y2 = b + k * x2
    e = lambda a_, b_: f"$y = {lin(a_, b_)}$"  # noqa: E731
    f = lambda x: k * x + b  # noqa: E731
    expr = f"{float(k):.6f}*x + {b}" if q in (3,) else f"{dec(k)}*x + {b}"
    return Q("What is an equation of the line graphed in the $xy$-plane?", e(k, b), e(F(y2 - b, x2), y2 - F(y2 - b, x2) * x2),
             wrong=differ(f, [(e(-k, b), lambda x: -k * x + b, "Has the slope going the wrong way."), (e(1 / k, b), lambda x: x / k + b, "Turns the slope upside down. Slope is rise over run."), (e(k, -b), lambda x: k * x - b, "Has the wrong sign on the $y$-intercept."), (e(b, k), lambda x: b * x + k, "Swaps the slope and the $y$-intercept."), (e(-1 / k, b), lambda x: -x / k + b, "This line is perpendicular to the one shown.")]),
             figure={"kind": "plot", "functions": [{"expr": expr.replace("+ -", "- ")}], "points": [{"x": 0, "y": b, "label": f"(0, {b})"}, {"x": x2, "y": int(y2), "label": f"({x2}, {int(y2)})"}], "x": {"min": -7, "max": 7, "step": 1}, "y": {"min": -7, "max": 7, "step": 1}, "equal": True},
             step=f"The line crosses the $y$-axis at ${b}$, and from $(0, {b})$ to $({x2}, {num(y2)})$ the slope is ${num(k)}$.", trap="Slope is the change in $y$ over the change in $x$, in that order.", full=f"Slope: $\\frac{{{num(y2)} - {par(b)}}}{{{x2} - 0}} = {num(k)}$. Intercept: ${b}$. So $y = {lin(k, b)}$.", how="Read the two marked points, then rebuilt the line from them.")


@sat(f"{ALG}.systems", 2, "solve a system for what is asked")
def system_for_a_sum(r):
    x, y = r.randrange(-8, 13), r.randrange(-8, 13)
    a, b, c_, d = r.randrange(1, 7), r.choice([-5, -4, -3, -2, 2, 3, 4, 5]), r.randrange(1, 7), r.choice([-5, -4, -3, -1, 1, 3, 4, 5])
    det = a * d - b * c_
    if det == 0 or x == y or 0 in (x, y):
        return None
    p, q = a * x + b * y, c_ * x + d * y
    i, j = r.choice([(1, 1), (1, -1), (1, 0), (0, 1), (2, 1)])
    ask = two(i, j) if i and j else "x" if i else "y"
    key = i * F(p * d - b * q, det) + j * F(a * q - c_ * p, det)
    found = only((s, t) for s in range(-40, 41) for t in range(-40, 41) if a * s + b * t == p and c_ * s + d * t == q)
    return Q(f"${two(a, b)} = {num(p)}$\n\n${two(c_, d)} = {num(q)}$\n\nThe solution to the given system of equations is $(x, y)$. What is the value of ${ask}$?", key, i * found[0] + j * found[1], kind="number" if r.random() < .5 else "one",
             wrong=[(x, "The value of $x$."), (y, "The value of $y$."), (x + y, "The value of $x + y$."), (x - y, "The value of $x - y$."), (-key, "Loses a sign."), (p + q, "Adds the two right sides."), (key + 1, "An arithmetic slip of 1."), (key - 1, "An arithmetic slip of 1."), (key - 2, "An arithmetic slip."), (x * y, "The product $xy$.")],
             step="Multiply one or both equations so one letter cancels, then substitute back.", trap=f"The question asks for ${ask}$. Check that before you pick or type the first number you find.", full=f"Solving gives $x = {num(x)}$ and $y = {num(y)}$. Check in the first equation: ${a}({num(x)}) {signed(b)}({num(y)}) = {num(p)}$. So ${ask} = {num(key)}$.", how="Solved by elimination, then checked every pair of integers from -40 to 40.")


@sat(f"{ALG}.systems", 3, "when two lines are the same line")
def same_line(r):
    a, b, k, c_ = r.randrange(2, 9), r.randrange(2, 9), r.choice([2, 3, 4, 5, F(1, 2), F(3, 2)]), r.randrange(3, 20)
    inf = r.random() < .5
    A, C = a * k, c_ * k + (0 if inf else r.choice([1, 2, 5]))
    key = F(b) * k
    if any(F(v).denominator > 1 for v in (A, C, key)):
        return None
    hits = only(F(t, 2) for t in range(1, 200) if a * F(t, 2) - b * A == 0 and (c_ * A == C * a) == inf)
    return Q(f"${two(a, b)} = {c_}$\n\n${poly([A, 0])} + ky = {num(C)}$\n\nIn the given system of equations, $k$ is a constant. The system has {'infinitely many solutions' if inf else 'no solution'}. What is the value of $k$?", key, hits, kind="number" if r.random() < .5 else "one",
             wrong=[(b, "Copies the coefficient of $y$ without scaling it."), (-key, "Has the wrong sign."), (F(b) / k, "Divides by the scale factor instead of multiplying."), (A, "The coefficient of $x$."), (b + A - a, f"Adds {num(A - a)} to both coefficients instead of scaling."), (k, "The scale factor itself."), (key + 1, "An arithmetic slip of 1."), (F(a * A, b), "Multiplies the $x$ coefficients together.")],
             step=f"The second equation's $x$ term is ${num(k)}$ times the first one's, so the $y$ term must be too.", trap="Infinitely many solutions means every part scales the same way. No solution means the left sides match but the right sides do not.", full=f"${a} \\times {num(k)} = {num(A)}$, so $k = {b} \\times {num(k)} = {num(key)}$. The right sides are {c_} × {num(k) if F(k).denominator == 1 else m(k)} = {num(c_ * k)} and {num(C)}, " + ("which match, so the two equations are the same line." if inf else "which do not match, so the lines are parallel."), how="Scaled the first equation, then checked values of k in half steps.")


@sat(f"{ALG}.systems", 2, "count and value equations")
def two_kinds(r):
    p, q, x, y = r.randrange(3, 15), r.randrange(4, 25), r.randrange(8, 60), r.randrange(8, 60)
    if abs(p - q) < 2 or x == y:
        return None
    n, t = x + y, p * x + q * y
    a, b, line = r.choice([("small", "large", f"A shop sold {n} plants in one day. Small plants cost {usd(p)} each and large plants cost {usd(q)} each. The sales came to {usd(t)}."), ("short", "long", f"A parking garage sold {n} tickets on Saturday. It charges {usd(p)} for a short stay and {usd(q)} for a long stay, and it took in {usd(t)}.")])
    noun = "plants" if a == "small" else "stays"
    ask_y = r.random() < .5
    key = F(t - p * n, q - p) if ask_y else F(q * n - t, q - p)
    slow = only(i for i in range(n + 1) if p * i + q * (n - i) == t)
    return Q(f"{line} How many {b if ask_y else a} {noun} were {'sold' if noun == 'plants' else 'there'}?", key, n - slow if ask_y else slow, ok=lambda v: 0 < v < n and F(v).denominator == 1,
             wrong=[(x if ask_y else y, f"The number of {a if ask_y else b} {noun}."), (n // 2, "Splits the total evenly."), (t // (p + q), "Divides the money by the two prices added together."), (key + 2, "An arithmetic slip."), (key - 2, "An arithmetic slip."), (t // (q if ask_y else p) if t // (q if ask_y else p) < n else None, "Divides all the money by one price."), (abs(x - y), "The difference between the two counts."), (key + 5, "An arithmetic slip."), (key - 5, "An arithmetic slip.")],
             step=f"Write one equation for the count, $x + y = {n}$, and one for the money, ${two(p, q)} = {t}$.", trap="After solving, check which kind the question asks about. The other count is always among the choices.", full=f"If all {n} cost {usd(p)}, the total would be {usd(p * n)}. The real total is {usd(t - p * n)} more, and each {b} one adds {usd(q - p)}, so there were {y} {b} and {x} {a} {noun}." if q > p else f"If all {n} cost {usd(q)}, the total would be {usd(q * n)}. The real total is {usd(t - q * n)} more, and each {a} one adds {usd(p - q)}, so there were {x} {a} and {y} {b} {noun}.", how="Solved the pair of equations, then checked every possible split.")


@sat(f"{ALG}.inequalities", 2, "round the right way for the situation")
def most_it_can_hold(r):
    base, each, cap = r.randrange(20, 200, 5), r.randrange(7, 45), r.randrange(400, 1500, 50)
    key = (cap - base) // each
    if (cap - base) % each < 2 or key < 5:
        return None
    line = r.choice([f"An elevator can carry at most {cap} pounds. An operator who weighs {base + 100} pounds is loading boxes that weigh {each} pounds each." if cap > base + 100 + 5 * each else "", f"A club has {usd(cap)} to spend on a picnic. The site costs {usd(base)}, and food costs {usd(each)} a person."])
    if not line:
        return None
    b = base + 100 if "elevator" in line else base
    key = (cap - b) // each
    if (cap - b) % each == 0:
        return None
    return Q(f"{line} What is the greatest number of {'boxes the operator can take in one trip' if 'elevator' in line else 'people who can come'}?", key, max(n for n in range(0, 500) if b + each * n <= cap), kind="number",
             step=f"Solve ${b} + {each}n \\le {cap}$.", trap="The answer must be a whole number, and rounding up would go over the limit. Round down.", full=f"${each}n \\le {cap - b}$, so $n \\le {float(F(cap - b, each)):.2f}$ (rounded). With {key} the total is {b + key * each:,}, and with {key + 1} it is {b + (key + 1) * each:,}, which is over {cap:,}.", how="Solved the inequality, then checked by adding one at a time.")


@sat(f"{ALG}.inequalities", 2, "test a point in two inequalities")
def point_in_the_region(r):
    a, b, c_, d = r.choice([-3, -2, 2, 3]), r.randrange(-6, 7), r.choice([-2, -1, 1]), r.randrange(-6, 9)
    if a == c_ or not b or not d:
        return None
    f1, f2 = (lambda x, y: y > a * x + b), (lambda x, y: y < c_ * x + d)
    pts = [(x, y) for x in range(-6, 7) for y in range(-9, 10)]
    good = [p for p in pts if f1(*p) and f2(*p)]
    one = [p for p in pts if f1(*p) and not f2(*p)]
    two_ = [p for p in pts if f2(*p) and not f1(*p)]
    none = [p for p in pts if not f1(*p) and not f2(*p)]
    if len(good) < 3 or not (one and two_ and none):
        return None
    k = r.choice(good)
    s = lambda p: f"$({num(p[0])}, {num(p[1])})$"  # noqa: E731
    bad = [(r.choice(one), "Fits the first inequality but not the second."), (r.choice(two_), "Fits the second inequality but not the first."), (r.choice(none), "Fits neither one.")]
    return Q(f"$y > {lin(a, b)}$\n\n$y < {lin(c_, d)}$\n\nWhich point $(x, y)$ is a solution to the given system of inequalities?", k, only(p for p in [k, *[x for x, _ in bad]] if a * p[0] + b - p[1] < 0 < c_ * p[0] + d - p[1]), show=s, wrong=bad,
             step="Put each point into both inequalities. It has to pass both.", trap="A point that passes one inequality looks right until you try the other.", full=f"At {s(k)}: ${a}({num(k[0])}) {signed(b)} = {num(a * k[0] + b)}$, and ${num(k[1])} > {num(a * k[0] + b)}$. Also ${num(c_ * k[0])} {signed(d)} = {num(c_ * k[0] + d)}$, and ${num(k[1])} < {num(c_ * k[0] + d)}$. Both hold.", how="Tested each point, then checked again with the inequalities rearranged.")


@sat(f"{ALG}.linear_functions", 2, "slope from standard form")
def slope_of_a_perpendicular(r):
    a, b, c_ = r.randrange(2, 10), r.choice([-9, -7, -5, -4, -3, 3, 4, 5, 7, 9]), r.randrange(3, 40)
    perp = r.random() < .6
    if gcd(a, b) > 1:
        return None
    s = F(-a, b)
    p1, p2 = (0, F(c_, b)), (1, F(c_ - a, b))
    rise = p2[1] - p1[1]
    key = -1 / s if perp else s
    chk = F(-1) / rise if perp else rise
    return Q(f"In the $xy$-plane, line $\\ell$ is defined by ${two(a, b)} = {c_}$. Line $n$ is {'perpendicular' if perp else 'parallel'} to line $\\ell$. What is the slope of line $n$?", key, chk, kind="one", shuffle=True, show=m,
             wrong=[(w, why) for w, why in [(s, "The slope of line $\\ell$, which a parallel line would have."), (-s, "Has the wrong sign."), (1 / s, "Flips the slope but does not change its sign." if perp else "Turns the slope upside down."), (-1 / s, "The slope of a perpendicular line."), (F(a), "Reads the coefficient of $x$ as the slope."), (F(c_, b), "The $y$-intercept of line $\\ell$.")] if w != key],
             step=f"Solve for $y$: $y = {lin(s, F(c_, b))}$, so line $\\ell$ has slope ${num(s)}$.", trap="In $Ax + By = C$ the slope is $-\\frac{A}{B}$, not $A$.", full=(f"A perpendicular line has the negative reciprocal of ${num(s)}$, which is ${num(key)}$." if perp else f"Parallel lines have equal slopes, so the answer is ${num(key)}$."), how="Rearranged the equation, then checked with two points on the line.")


@sat(f"{ALG}.linear_functions", 1, "use two values of a linear function")
def value_from_two(r):
    k, b, x1 = r.choice([-5, -4, -3, -2, 2, 3, 4, 5, 6]), r.randrange(-15, 30), r.randrange(-4, 5)
    x2 = x1 + r.randrange(2, 6)
    x3 = x2 + r.randrange(2, 9)
    f = lambda x: k * x + b  # noqa: E731
    s = F(f(x2) - f(x1), x2 - x1)
    walk, at = f(x2), x2
    while at < x3:
        walk, at = walk + k, at + 1
    return Q(f"For the linear function $f$, $f({x1}) = {num(f(x1))}$ and $f({x2}) = {num(f(x2))}$. What is the value of $f({x3})$?", f(x1) + s * (x3 - x1), walk, kind="number",
             step=f"The slope is $\\frac{{{num(f(x2))} - {par(f(x1))}}}{{{x2} - {par(x1)}}} = {num(k)}$.", trap=f"From $x = {x2}$ to $x = {x3}$ is {x3 - x2} steps, not {x3}.", full=f"$f({x3}) = {num(f(x2))} + {x3 - x2}({num(k)}) = {num(f(x3))}$.", how="Used the slope, then checked by stepping x up by 1.")


@sat(f"{ALG}.linear_two", 1, "intercepts")
def where_it_crosses(r):
    a, b, u, v = r.randrange(2, 12), r.choice([-9, -8, -7, -5, -4, -3, 3, 4, 5, 6, 7, 8]), r.randrange(-9, 10), 0
    axis = r.choice("xy")
    c_ = (a if axis == "x" else b) * u
    if not c_:
        return None
    other = F(c_, b if axis == "x" else a)
    key = F(c_, a if axis == "x" else b)
    slow = only(F(n, 6) for n in range(-300, 301) if (a * F(n, 6) if axis == "x" else b * F(n, 6)) == c_)
    pt = lambda t: f"$({num(t)}, 0)$" if axis == "x" else f"$(0, {num(t)})$"  # noqa: E731
    return Q(f"In the $xy$-plane, what is the ${axis}$-intercept of the graph of ${two(a, b)} = {num(c_)}$?", pt(key), pt(slow),
             wrong=[(pt(-key), "Has the wrong sign."), (pt(other), "The value for the other axis."), (pt(c_), "Uses the number on the right without dividing."), (f"$(0, {num(key)})$" if axis == "x" else f"$({num(key)}, 0)$", "Right number, wrong axis."), (pt(a if axis == "x" else b), f"Uses the coefficient of ${axis}$.")],
             step=f"On the ${axis}$-axis, ${'y' if axis == 'x' else 'x'} = 0$.", trap=f"Set the other variable to 0, not ${axis}$.", full=f"With ${'y' if axis == 'x' else 'x'} = 0$, ${num(a if axis == 'x' else b) + axis} = {num(c_)}$, so ${axis} = {num(key)}$.", how="Set the other variable to zero, then checked by searching along the axis.")


# ---- advanced math ----
@sat(f"{ADV}.equivalent", 1, "subtract every term")
def subtract_polynomials(r):
    A, B = [r.randrange(2, 12), r.randrange(-9, 10), r.randrange(-9, 10)], [r.randrange(1, 9), r.randrange(-9, 10), r.randrange(-9, 10)]
    if 0 in A + B or A[0] == B[0]:
        return None
    k = [x - y for x, y in zip(A, B)]
    ev = lambda cs: (lambda x: cs[0] * x * x + cs[1] * x + cs[2])  # noqa: E731
    f = lambda x: ev(A)(x) - ev(B)(x)  # noqa: E731
    cand = [(k, ""), ([A[0] - B[0], A[1] + B[1], A[2] + B[2]], "Takes the minus sign to the first term only."), ([A[0] - B[0], A[1] - B[1], A[2] + B[2]], "Forgets to change the sign of the last term."), ([x + y for x, y in zip(A, B)], "Adds the two expressions."), ([-x for x in k], "Subtracts in the wrong order."), ([A[0] - B[0], A[1] + B[1], A[2] - B[2]], "Forgets to change the sign of the middle term.")]
    T = lambda cs: f"${poly(cs)}$"  # noqa: E731
    return Q(f"Which expression is equivalent to $({poly(A)}) - ({poly(B)})$?", T(k), only({T(cs) for cs, _ in cand if same(f, ev(cs))}), wrong=[(T(cs), w) for cs, w in cand[1:]],
             step="Change the sign of every term in the second set of parentheses, then combine like terms.", trap="The minus sign applies to all three terms, not only the first.", full=f"${poly(A)} {signed(-B[0])}x^2 {signed(-B[1])}x {signed(-B[2])}$ combines to ${poly(k)}$.".replace(" 1x", " x"), how="Combined like terms, then checked every choice at seven values of x.")


@sat(f"{ADV}.equivalent", 2, "factor and cancel")
def cancel_a_factor(r):
    p, q, s = r.sample([x for x in range(-9, 10) if x], 3)
    if p + q == 0 and r.random() < .7:
        return None
    k = r.choice([1, 2, 3])
    top = [k, -k * (p + q), k * p * q]
    bot = [1, -(p + s), p * s]
    f = lambda x: F(k * (x - p) * (x - q), (x - p) * (x - s))  # noqa: E731
    at = (F(1, 3), F(7, 5), 13, 17, -19)
    kq = lin(k, -k * q)
    cand = [(f"${fr(kq, lin(1, -s))}$", lambda x: F(k * (x - q)) / (x - s), ""), (f"${fr(kq, lin(1, -p))}$", lambda x: F(k * (x - q)) / (x - p), "Cancels the wrong factor in the bottom."), (f"${fr(lin(k, k * q), lin(1, s))}$", lambda x: F(k * (x + q)) / (x + s), "Reads the zeros of the factors with the wrong signs."), (f"${fr(lin(1, -s), kq)}$" if k == 1 else f"${fr(lin(1, -q), lin(1, -s))}$", (lambda x: F(x - s) / (x - q)) if k == 1 else (lambda x: F(x - q) / (x - s)), "Upside down." if k == 1 else f"Loses the factor of {k}."), (f"${fr(f'{lin(-k * (p + q), k * p * q)}', lin(-(p + s), p * s))}$", lambda x: F(-k * (p + q) * x + k * p * q) / (-(p + s) * x + p * s) if -(p + s) * x + p * s else 0, "Cancels the $x^2$ terms, which are parts of sums and not factors.")]
    if 0 in (p + q, p + s):
        return None
    return Q(f"Which expression is equivalent to ${fr(poly(top), poly(bot))}$, where $x > {max(abs(p), abs(q), abs(s))}$?", cand[0][0], only(t for t, g, _ in cand if same(f, g, at)), wrong=[(t, w) for t, _, w in cand[1:]],
             step=f"Factor both: ${fr((str(k) if k > 1 else '') + f'({lin(1, -p)})({lin(1, -q)})', f'({lin(1, -p)})({lin(1, -s)})')}$.", trap="Only whole factors cancel. Single terms like $x^2$ do not.", full=f"The factor ${lin(1, -p)}$ is in the top and the bottom, so it cancels and leaves {cand[0][0]}.", how="Factored, then checked every choice at five values of x.")


@sat(f"{ADV}.nonlinear_equations", 3, "one solution means a zero discriminant")
def exactly_one_solution(r):
    a, h = r.choice([1, 2, 3, 4, 5]), r.choice([x for x in range(-8, 9) if x])
    b, c_ = -2 * a * h, a * h * h
    move = r.choice([0, r.randrange(1, 10)])
    key = F(b * b, 4 * a) + move
    slow = only(k for k in range(-20, 700) if len({x for x in range(-60, 61) if a * x * x + b * x + k - move == 0}) == 1 and b * b == 4 * a * (k - move))
    return Q(f"${poly([a, b, 0])} + k = {move}$\n\nIn the given equation, $k$ is a constant. The equation has exactly one distinct real solution. What is the value of $k$?", key, slow, kind="number",
             step="Set the discriminant $b^2 - 4ac$ equal to 0.", trap=f"Move the {move} over first. In $ax^2 + bx + c = 0$, $c$ is $k - {move}$." if move else "One distinct solution means $b^2 - 4ac$ is exactly 0. Positive gives two solutions and negative gives none.",
             full=f"$({num(b)})^2 - 4({a})({'k - ' + str(move) if move else 'k'}) = 0$ gives ${'k - ' + str(move) if move else 'k'} = \\frac{{{b * b}}}{{{4 * a}}} = {c_}$" + (f", so $k = {num(key)}$" if move else "") + f". The equation is then ${a if a > 1 else ''}({lin(1, -h)})^2 = 0$.", how="Used the discriminant, then checked whole-number values of k by counting solutions.")


@sat(f"{ADV}.nonlinear_equations", 2, "solve by factoring")
def positive_solution(r):
    a, p, q = r.choice([1, 1, 2, 3]), r.randrange(1, 13), r.randrange(1, 13)
    # (ax - p)(x + q) = 0
    b, c_ = a * q - p, -p * q
    if gcd(a, p) > 1 or b == 0:
        return None
    key = (-b + isqrt(b * b - 4 * a * c_)) / F(2 * a)
    slow = only(F(n, 6) for n in range(1, 200) if a * F(n, 6) ** 2 + b * F(n, 6) + c_ == 0)
    return Q(f"${poly([a, b, 0])} = {-c_}$\n\nWhat is the positive solution to the given equation?", key, slow, kind="number",
             step=f"Bring everything to one side and factor: $({lin(a, -p)})({lin(1, q)}) = 0$.", trap="Set the equation equal to 0 before you factor. Setting each factor equal to the old right side does not work.", full=f"The solutions are $x = {num(F(p, a))}$ and $x = {num(-q)}$. The positive one is ${num(F(p, a))}$.", how="Used the quadratic formula, then checked by searching in steps of one sixth.")


@sat(f"{ADV}.nonlinear_functions", 2, "complete the square to find a minimum")
def lowest_value(r):
    a, h, k = r.choice([1, 1, 2, 3]), r.choice([x for x in range(-7, 8) if x]), r.randrange(-20, 21)
    cs = [a, -2 * a * h, a * h * h + k]
    if cs[2] == 0 or k in (0, h):
        return None
    ask = r.choice(["value", "where"])
    f = lambda x: cs[0] * x * x + cs[1] * x + cs[2]  # noqa: E731
    low = min(range(-40, 41), key=f)
    v = F(-cs[1], 2 * a)
    return Q(f"$f(x) = {poly(cs)}$\n\n" + ("What is the minimum value of the given function?" if ask == "value" else "For what value of $x$ does the given function reach its minimum?"), f(v) if ask == "value" else v, f(low) if ask == "value" else low,
             wrong=[(h if ask == "value" else k, "The value of $x$ where the minimum happens, not the minimum itself." if ask == "value" else "The minimum value, not where it happens."), (-h, "Has the sign of $x$ backward."), (cs[2], "The value when $x = 0$."), (2 * h, "Forgets the 2 in $-\\frac{b}{2a}$."), (cs[1], "The coefficient of $x$."), (-k, "Loses a sign."), (f(-h), "Puts in the opposite value of $x$."), (h * h, "The square of the $x$-value."), (k + a if ask == "value" else h + 1, "One step away from the lowest point.")],
             step=f"The lowest point is at $x = -\\frac{{b}}{{2a}} = {num(v)}$.", trap="Read the question twice. The place where the minimum happens and the minimum value are different numbers.", full=f"In vertex form, $f(x) = {a if a > 1 else ''}({lin(1, -h)})^2 {signed(k)}$. The square is never negative, so the least value is ${num(k)}$, at $x = {num(h)}$.", how="Used the vertex formula, then checked integers from -40 to 40.")


@sat(f"{ADV}.nonlinear_functions", 2, "build an exponential model")
def exponential_model(r):
    P, rate, per, up = r.randrange(200, 9000, 50), r.choice([2, 3, 4, 5, 6, 8, 12, 15, 20]), r.choice([1, 1, 3, 5, 10]), r.random() < .6
    what = r.choice(["The number of subscribers to a newsletter", "The population of a small town", "The number of bees in a hive"]) if up else r.choice(["The value of a tractor, in dollars,", "The amount of a medicine in a patient's blood, in micrograms,", "The population of a rare bird"])
    unit = "hours" if "blood" in what else "years"
    b = F(100 + rate if up else 100 - rate, 100)
    step_ = f"every {per} {unit}" if per > 1 else f"each {unit[:-1]}"
    ex = fr("t", per) if per > 1 else "t"
    F_ = lambda base, e: f"$f(t) = {num(P)}({dec(base)})^{{{e}}}$"  # noqa: E731
    want = F(P)
    for _ in range(2):
        want = want * (100 + rate if up else 100 - rate) / 100
    c2 = F(100 - rate if up else 100 + rate, 100)
    rows = [(F_(b, ex), P * b**2, ""), (F_(c2, ex), P * c2**2, f"Has the amount {'shrinking' if up else 'growing'}."), (F_(F(rate, 100), ex), P * F(rate, 100) ** 2, f"Multiplies by only {rate} percent each time, which would wipe out nearly everything."), (F_(b, f"{per}t") if per > 1 else F_(1 + F(rate, 10), ex), P * b ** (2 * per * per) if per > 1 else P * (1 + F(rate, 10)) ** 2, f"Multiplies the exponent by {per} instead of dividing. The change would come far too often." if per > 1 else f"{rate} percent is {dec(F(rate, 100))}, not {dec(F(rate, 10))}."), (f"$f(t) = {num(P)} {'+' if up else '-'} {dec(P * F(rate, 100))}t$" if per == 1 else F_(b, "t"), P + (1 if up else -1) * P * F(rate, 100) * 2 if per == 1 else P * b ** (2 * per), "Changes by the same amount each time, not the same percent." if per == 1 else f"Applies the change every {unit[:-1]}, not every {per}.")]
    return Q(f"{what} is {P:,} now and is expected to {'increase' if up else 'decrease'} by {rate}% {step_}. Which function gives the expected number $t$ {unit} from now?".replace("expected number", "expected value" if "value" in what else "expected amount" if "amount" in what else "expected number"), rows[0][0], only(t for t, v, _ in rows if v == want), wrong=[(t, w) for t, _, w in rows[1:]],
             step=f"{'An increase' if up else 'A decrease'} of {rate}% multiplies the amount by {dec(b)}.", trap="The number in parentheses is the whole factor, not the percent." + (f" And $t$ {unit} holds $\\frac{{t}}{{{per}}}$ of the {per}-{unit[:-1]} steps." if per > 1 else ""), full=f"Start at {P:,} and multiply by {dec(b)} {step_}. After $t$ {unit} that has happened ${ex}$ times, so the function is {rows[0][0]}.", how="Built the model, then checked each choice against two steps worked by hand.")


@sat(f"{ADV}.nonlinear_equations", 3, "where a line meets a parabola")
def line_meets_parabola(r):
    p, q = r.sample([x for x in range(-7, 9) if x], 2)
    k, h = r.choice([-4, -3, -2, 2, 3, 4]), r.randrange(-9, 10)
    b, c_ = k - (p + q), h + p * q
    if not b or not c_ or not h or p + q == 0:
        return None
    pts = [x for x in range(-50, 51) if x * x + b * x + c_ == k * x + h]
    ask = r.choice(["product", "sum", "greater"])
    key = {"product": F(c_ - h), "sum": F(k - b), "greater": F(max(p, q))}[ask]
    chk = {"product": pts[0] * pts[1], "sum": sum(pts), "greater": max(pts)}[ask]
    text = {"product": "What is the product of the $x$-coordinates of the two points?", "sum": "What is the sum of the $x$-coordinates of the two points?", "greater": "What is the greater of the two $x$-coordinates?"}[ask]
    return Q(f"$y = {poly([1, b, c_])}$\n\n$y = {lin(k, h)}$\n\nIn the $xy$-plane, the graphs of the given equations meet at two points. {text}", key, chk, kind="number" if key > 0 and r.random() < .5 else "one",
             wrong=[(p + q, "The sum of the $x$-coordinates."), (p * q, "The product of the $x$-coordinates."), (max(p, q), "The greater $x$-coordinate."), (min(p, q), "The lesser $x$-coordinate."), (c_, "Reads the constant of the parabola and ignores the line."), (-b, "Uses the parabola and ignores the line."), (-key, "Loses a sign."), (c_ + h, "Adds the constants instead of subtracting."), (key + 1, "An arithmetic slip of 1.")],
             step=f"Set them equal: ${poly([1, b - k, c_ - h])} = 0$.", trap="Take the line away from both sides first. The parabola's own roots are not the answer.", full=f"${poly([1, b - k, c_ - h])} = ({lin(1, -p)})({lin(1, -q)})$, so the graphs meet at $x = {num(p)}$ and $x = {num(q)}$. The answer is ${num(key)}$.", how="Set the two equal, then checked every integer from -50 to 50.")


@sat(f"{ADV}.equivalent", 3, "rational exponents")
def fractional_powers(r):
    n, p, q, s = r.choice([2, 3, 4, 5]), r.randrange(1, 8), r.choice([2, 3, 4, 6]), r.randrange(1, 6)
    if gcd(p, n) > 1 or gcd(s, q) > 1 or n == q:
        return None
    div = r.random() < .4
    e = F(p, n) - F(s, q) if div else F(p, n) + F(s, q)
    if e <= 0 or e.denominator == 1:
        return None
    T = lambda v: f"${pw('x', fr(v.numerator, v.denominator) if v.denominator > 1 else v.numerator)}$"  # noqa: E731
    left, right = (root(pw("x", p) if p > 1 else "x", n)), root(pw("x", s) if s > 1 else "x", q)
    d = n * q
    # With x = 2^(nq) both roots are whole powers of 2.
    val = 2 ** (p * q - s * n) if div else 2 ** (p * q) * 2 ** (s * n)
    slow = F(val.bit_length() - 1, d)
    return Q(f"Which expression is equivalent to ${_join(left, right, div)}$, where $x > 0$?", T(e), T(slow),
             wrong=[(T(F(p * s, n * q)), "Multiplies the exponents."), (T(F(p + s, n + q)), "Adds the tops and the bottoms separately."), (T(F(n, p) + F(q, s)), "Turns each exponent upside down."), (T(F(p + s, n * q)), "Adds the tops without a common denominator."), (T(F(p, n) + F(s, q)) if div else T(abs(F(p, n) - F(s, q)) or F(1, 7)), "Adds the exponents, but division subtracts them." if div else "Subtracts the exponents, but multiplication adds them.")],
             step=f"Rewrite with fractions: ${pw('x', fr(p, n))}$ and ${pw('x', fr(s, q))}$.", trap="In $\\sqrt[n]{x^m}$ the root goes in the bottom of the fraction.", full=f"{'Dividing subtracts' if div else 'Multiplying adds'} the exponents: ${fr(p, n)} {'-' if div else '+'} {fr(s, q)} = {num(e)}$. The result is {T(e)}.", how=f"Combined the exponents, then checked with x = 2 to the power {d}, where both roots are whole.")


def _join(a, b, div):
    return fr(a, b) if div else a + r" \cdot " + b


@sat(f"{ADV}.nonlinear_functions", 2, "zeros, factors and values")
def factored_cubic(r):
    p, q, s = r.sample([x for x in range(-6, 7) if x], 3)
    k = r.choice([1, 2, 3])
    f = lambda x: k * (x - p) * (x - q) * (x - s)  # noqa: E731
    facs = "".join(f"({lin(1, -v)})" for v in (p, q, s))
    zeros = {f"$({num(v)}, 0)$" for v in range(-20, 21) if f(v) == 0}
    bad = [(-v, "Has the wrong sign. The factor is zero when $x$ cancels the number in it.") for v in (p, q, s) if -v not in (p, q, s)] + [(k * p * q * s * -1, "The value of $f(0)$, which belongs on the $y$-axis."), (p + q + s, "Adds the zeros."), (0, "The function is not zero at $x = 0$."), (k if k not in (p, q, s) else 7, "The number in front only stretches the graph.")]
    show = lambda v: f"$({num(v)}, 0)$"  # noqa: E731
    return Q(f"The function $f$ is defined by $f(x) = {k if k > 1 else ''}{facs}$. Which of the following is an $x$-intercept of the graph of $y = f(x)$ in the $xy$-plane?", show(p), only(z for z in zeros if z == show(p)), wrong=[(show(v), w) for v, w in bad if v not in (p, q, s)],
             step="The graph meets the $x$-axis where a factor equals 0.", trap=f"The factor ${lin(1, -p)}$ is zero at $x = {num(p)}$. Its sign is the opposite of the one you see.", full=f"The zeros are ${num(p)}$, ${num(q)}$ and ${num(s)}$. Of these, only $({num(p)}, 0)$ is listed.", how="Set each factor to zero, then checked every integer from -20 to 20.")


@sat(f"{ADV}.nonlinear_functions", 2, "match a parabola to its equation")
def parabola_on_a_graph(r):
    h, k, a = r.choice([-3, -2, -1, 1, 2, 3]), r.choice([-4, -3, -2, 1, 2, 3]), r.choice([1, -1, 2, -2])
    if h == k:
        return None
    e = lambda a_, h_, k_: f"$y = {'-' if a_ < 0 else ''}{abs(a_) if abs(a_) > 1 else ''}({lin(1, -h_)})^2 {signed(k_)}$"  # noqa: E731
    f = lambda a_, h_, k_: (lambda x: a_ * (x - h_) ** 2 + k_)  # noqa: E731
    rows = [((a, h, k), ""), ((a, -h, k), "The vertex would be on the other side of the $y$-axis."), ((-a, h, k), "Opens the wrong way."), ((a, h, -k), "The vertex would be on the other side of the $x$-axis."), ((a, k, h), "Swaps the coordinates of the vertex."), ((-a, -h, k), "Opens the wrong way, with the vertex on the wrong side.")]
    seen = [(h, k), (h + 1, k + a), (h - 1, k + a)]
    return Q("The graph of $y = f(x)$ is shown in the $xy$-plane, where $f$ is a quadratic function. Which equation could define the graph?", e(a, h, k), only(e(*t) for t, _ in rows if all(f(*t)(x) == y for x, y in seen)), wrong=[(e(*t), w) for t, w in rows[1:]],
             figure={"kind": "plot", "functions": [{"expr": f"{a}*(x - {h})^2 + {k}".replace("- -", "+ ").replace("+ -", "- ")}], "points": [{"x": h, "y": k, "label": f"({h}, {k})"}, {"x": h + 1, "y": k + a, "label": f"({h + 1}, {k + a})"}], "x": {"min": -7, "max": 7, "step": 1}, "y": {"min": -8, "max": 8, "step": 2}},
             step=f"The vertex is $({h}, {k})$, so the equation has the form $y = a({lin(1, -h)})^2 {signed(k)}$.", trap="In $(x - h)^2$ the sign inside is the opposite of the vertex's $x$-coordinate.", full=f"It opens {'up' if a > 0 else 'down'}, so $a$ is {'positive' if a > 0 else 'negative'}. One step to the right of the vertex, $y$ changes by ${a}$, so $a = {a}$.", how="Used the vertex, then checked every choice against three points on the graph.")


@sat(f"{ADV}.nonlinear_equations", 3, "sum of the solutions without solving")
def sum_of_solutions(r):
    a, b, c_ = r.choice([2, 3, 4, 5, 6]), r.randrange(-40, 41), r.randrange(-60, 0)
    if b >= 0 or F(-b, a).denominator == 1 and r.random() < .5:
        return None
    key = F(-b, a)
    # Second method: the axis of symmetry is halfway between the solutions. Find it from two equal values.
    f = lambda x: a * x * x + b * x + c_  # noqa: E731
    mid = F(f(1) - f(-1), -4 * a)
    return Q(f"What is the sum of the solutions to the equation ${poly([a, b, c_])} = 0$?", key, 2 * mid, kind="number",
             step="For $ax^2 + bx + c = 0$, the solutions add to $-\\frac{b}{a}$.", trap="The solutions themselves are messy. The question needs only their sum.", full=f"$-\\frac{{b}}{{a}} = -\\frac{{{b}}}{{{a}}} = {num(key)}$. (The quadratic formula shows why: the square root is added in one solution and subtracted in the other, so it cancels.)", how="Used the coefficients, then checked with the graph's line of symmetry.")


@sat(f"{ADV}.equivalent", 2, "solve a formula for one letter")
def solve_the_formula(r):
    n, d = r.choice([(1, 2), (1, 3), (2, 3), (3, 4), (2, 5)])
    a, b, c_, u = r.choice([("P", "k", "m", "g"), ("V", "w", "h", "t"), ("E", "q", "r", "s"), ("T", "n", "a", "v")])
    k = r.randrange(2, 10)
    co = fr(n, d)
    vals = {b: F(6), c_: F(4), u: F(3)}
    A = F(n, d) * vals[b] * vals[c_] + k * vals[u]
    B, C, U = vals[b], vals[c_], vals[u]
    left = f"{a} - {k}{u}"
    rows = [(f"${b} = {fr(f'{d}({left})' if d > 1 else left, (str(n) if n > 1 else '') + c_)}$", F(d) * (A - k * U) / (n * C), ""), (f"${b} = {fr(f'{n}({left})' if n > 1 else left, f'{d}{c_}')}$", F(n) * (A - k * U) / (d * C), f"Multiplies by {m(F(n, d))} where it should divide."), (f"${b} = {fr(f'{d}{a}', (str(n) if n > 1 else '') + c_)} - {k}{u}$", F(d) * A / (n * C) - k * U, f"Subtracts ${k}{u}$ last. It has to go first, before dividing."), (f"${b} = {fr(f'{d}({a} + {k}{u})', (str(n) if n > 1 else '') + c_)}$", F(d) * (A + k * U) / (n * C), f"Adds ${k}{u}$ instead of subtracting it."), (f"${b} = {fr((str(n) if n > 1 else '') + c_, f'{d}({left})')}$", F(n) * C / (d * (A - k * U)), "Upside down.")]
    return Q(f"${a} = {co}{b}{c_} + {k}{u}$\n\nThe given equation relates the positive numbers ${a}$, ${b}$, ${c_}$, and ${u}$. Which equation correctly gives ${b}$ in terms of ${a}$, ${c_}$, and ${u}$?", rows[0][0], only(t for t, v, _ in rows if v == B), wrong=[(t, w) for t, _, w in rows[1:]],
             step=f"Subtract ${k}{u}$ first, then undo the multiplication.", trap=f"Dividing by {m(F(n, d))} is multiplying by {m(F(d, n))}.", full=f"${left} = {co}{b}{c_}$. Multiply by {m(F(d, n))} and divide by ${c_}$: {rows[0][0]}.", how="Rearranged the formula, then checked every choice with real numbers.")


@sat(f"{ADV}.nonlinear_functions", 3, "shift a graph")
def moved_point(r):
    x, y, h, k = r.randrange(-6, 9), r.randrange(-6, 9), r.choice([-5, -4, -3, -2, 2, 3, 4, 5]), r.choice([-7, -6, -4, -3, 3, 4, 6, 7])
    if x == 0 or y == 0:
        return None
    s = lambda p: f"$({num(p[0])}, {num(p[1])})$"  # noqa: E731
    f = {x: y}                       # the one value we know
    slow = only((t, f[t + h] + k) for t in range(-30, 31) if t + h in f)
    return Q(f"The graph of $y = f(x)$ passes through the point {s((x, y))}. If $g(x) = f({lin(1, h)}) {signed(k)}$, which point must be on the graph of $y = g(x)$?", (x - h, y + k), slow, show=s,
             wrong=[((x + h, y + k), "Moves the graph the wrong way sideways. Adding inside the parentheses shifts it left." if h > 0 else "Moves the graph the wrong way sideways. Subtracting inside the parentheses shifts it right."), ((x - h, y - k), "Moves the graph the wrong way up or down."), ((x + h, y - k), "Moves both ways backward."), ((x + k, y + h), "Swaps the two shifts."), ((x, y + k), "Leaves out the sideways shift.")],
             step=f"You know $f({num(x)})$, so choose the input that makes ${lin(1, h)} = {num(x)}$.", trap="A number added inside the parentheses moves the graph the opposite way from its sign.", full=f"${lin(1, h)} = {num(x)}$ when $x = {num(x - h)}$. Then $g({num(x - h)}) = f({num(x)}) {signed(k)} = {num(y + k)}$.", how="Solved for the input, then checked every integer input from -30 to 30.")
