"""ACT Mathematics templates. Four choices each, in the enhanced format."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import product
from math import gcd, lcm

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, ordinal, par, people, poly, pw, same, signed, surd, template, two, usd

act = partial(template, "act")
SLIPS = [(1, "An arithmetic slip of 1."), (-1, "An arithmetic slip of 1."), (2, "An arithmetic slip."), (-2, "An arithmetic slip.")]


def near(v):
    return [(v + d, why) for d, why in SLIPS]


# ---- algebra and functions ----
@act("math.functions.notation", 1, "put a negative number into a function")
def function_at_a_negative(r):
    a, b, k, x = r.choice([-3, -2, 2, 3, 4]), r.choice([-7, -5, -4, -3, 3, 4, 5, 6]), r.randrange(-12, 13), -r.randrange(2, 6)
    if not k:
        return None
    horner = (a * x + b) * x + k
    return Q(f"If $f(x) = {poly([a, b, k])}$, what is $f({x})$?", a * x * x + b * x + k, horner,
             wrong=[(-a * x * x + b * x + k, f"Squares ${x}$ and gets a negative number."), (a * x * x - b * x + k, f"Loses the minus sign in ${num(b)}({x})$."), (a * a * x * x + b * x + k, f"Squares the ${a}$ as well as the $x$."), (2 * a * x + b * x + k, "Doubles $x$ instead of squaring it."), (a * x * x + b * x - k, "Has the wrong sign on the last term."), (a * x * x + b * x, "Leaves off the last term.")],
             step=f"Put ${x}$ in parentheses: ${a}({x})^2 {signed(b)}({x}) {signed(k)}$.", trap="The square of a negative number is positive.", full=f"${num(a * x * x)} {signed(b * x)} {signed(k)} = {num(horner)}$.", how="Put the number in term by term, then checked with nested multiplication.")


@act("math.algebra.linear", 1, "slope between two points")
def slope_of_two_points(r):
    x1, y1, x2, y2 = (r.randrange(-9, 10) for _ in range(4))
    if x1 == x2 or y1 == y2 or abs(x2 - x1) == abs(y2 - y1):
        return None
    k = F(y2 - y1, x2 - x1)
    return Q(f"What is the slope of the line through the points $({x1}, {y1})$ and $({x2}, {y2})$ in the standard $(x, y)$ coordinate plane?", k, only(F(p, q) for q in range(1, 19) for p in range(-18, 19) if gcd(p, q) == 1 and p * (x2 - x1) == q * (y2 - y1)), show=m,
             wrong=[(1 / k, "Puts the change in $x$ on top."), (-k, "Subtracts in one order on top and the other on the bottom."), (-1 / k, "The slope of a perpendicular line."), (F(y2 + y1, x2 + x1) if x1 + x2 else None, "Adds the coordinates instead of subtracting."), (F(y2 - y1), "The change in $y$ only."), (F(y2 - y1, x2 + x1) if x1 + x2 else None, "Loses a minus sign in the bottom.")], shuffle=True,
             step=f"Change in $y$ over change in $x$: ${fr(f'{y2} - {par(y1)}', f'{x2} - {par(x1)}')}$.", trap="Subtract in the same order in both places.", full=f"${fr(y2 - y1, x2 - x1)}$" + (f" $= {num(k)}$." if F(y2 - y1, x2 - x1).denominator != x2 - x1 else "."), how="Used the slope formula, then checked by searching for the fraction that fits.")


@act("math.algebra.systems", 2, "when two plans cost the same")
def plans_cost_the_same(r):
    f1, r1, f2, r2 = r.randrange(5, 60, 5), r.randrange(6, 30), r.randrange(20, 160, 5), r.randrange(2, 20)
    if f2 <= f1 or r1 <= r2 or (f2 - f1) % (r1 - r2) or (f2 - f1) // (r1 - r2) < 3:
        return None
    t = F(f2 - f1, r1 - r2)
    slow = next(n for n in range(1, 400) if f1 + r1 * n == f2 + r2 * n)
    a, b, u = r.choice([("Riverside Gym", "Summit Gym", "month"), ("Ace Kayak Rental", "Bay Kayak Rental", "hour"), ("Studio North", "Studio South", "class")])
    return Q(f"{a} charges a {usd(f1)} fee plus {usd(r1)} per {u}. {b} charges a {usd(f2)} fee plus {usd(r2)} per {u}. For how many {u}{'es' if u == 'class' else 's'} is the total cost the same?", t, slow,
             wrong=[(F(f1 + f2, r1 + r2), "Adds the fees and the rates."), (F(f2 - f1, r1 + r2), "Adds the rates instead of subtracting."), (F(f1 + f2, r1 - r2), "Adds the fees instead of subtracting."), (F(f2 - f1), "The difference in the fees."), (F(r1 - r2), f"The difference in the price per {u}."), (F(f2, r2), "Uses only one of the companies."), *near(t)],
             step=f"Set the costs equal: ${f1} + {r1}n = {f2} + {r2}n$.", trap=f"Subtract the smaller rate from the larger one. The gap closes by {usd(r1 - r2)} each {u}.", full=f"The fees differ by {usd(f2 - f1)}, and that gap closes by {usd(r1 - r2)} per {u}. {f2 - f1} ÷ {r1 - r2} = {num(t)}.", how="Set the costs equal, then checked by adding one at a time.")


@act("math.algebra.quadratics", 2, "factor, then read the roots")
def larger_root(r):
    p, q = r.sample([x for x in range(-10, 11) if x], 2)
    if p + q == 0:
        return None
    big = r.random() < .5
    roots = [x for x in range(-40, 41) if x * x + p * q == (p + q) * x]
    return Q(f"What is the {'larger' if big else 'smaller'} of the 2 solutions to $x^2 = {lin(p + q, -p * q)}$?", max(p, q) if big else min(p, q), max(roots) if big else min(roots),
             wrong=[(min(p, q) if big else max(p, q), f"The {'smaller' if big else 'larger'} solution."), (-max(p, q), "Has the wrong sign. A factor of $x - a$ gives a solution of $a$."), (-min(p, q), "Has the wrong sign. A factor of $x - a$ gives a solution of $a$."), (p + q, "The sum of the solutions."), (p * q, "The product of the solutions."), *near(max(p, q) if big else min(p, q))],
             step=f"Move everything to one side: $({lin(1, -p)})({lin(1, -q)}) = 0$.", trap="Bring all the terms to one side before you factor, and watch the signs as they cross.", full=f"${poly([1, -p - q, p * q])} = 0$ gives $x = {num(p)}$ or $x = {num(q)}$.", how="Factored, then checked every integer from -40 to 40.")


@act("math.functions.exponential_log", 3, "turn a logarithm into a power")
def log_to_power(r):
    b, p, q = r.choice([(4, 3, 2), (8, 2, 3), (9, 3, 2), (27, 2, 3), (16, 3, 4), (25, 3, 2), (16, 3, 2), (8, 5, 3), (4, 5, 2), (9, 5, 2), (81, 3, 4), (32, 2, 5), (32, 3, 5), (64, 2, 3), (36, 3, 2), (49, 3, 2), (100, 3, 2), (64, 5, 6), (81, 5, 4), (125, 2, 3)])
    base = only(t for t in range(2, b + 1) if t**q == b)
    key = base**p
    return Q(f"If $\\log_{{{b}}} x = {fr(p, q)}$, then $x =$ ?", key, only(x for x in range(1, 40000) if x**q == b**p), ok=lambda v: v < 20000,
             wrong=[(F(b * p, q), f"Multiplies {b} by the fraction."), (b**p, "Uses the top of the fraction but not the root."), (base, "Takes the root but not the power."), (base * p, "Multiplies by the top of the fraction instead of raising to it."), (b * p, f"Multiplies {b} by {p}."), (base**q, "Uses the bottom of the fraction as the power."), (base ** (p + 1), "One power too many.")],
             step=f"Rewrite it as a power: $x = {b}^{{{fr(p, q)}}}$.", trap="In a fraction power, the bottom is the root and the top is the power.", full=f"The {'square' if q == 2 else 'cube' if q == 3 else ordinal(q)} root of {b} is {base}, and ${base}^{p} = {key}$.", how="Used the root and the power, then checked whole numbers until one fit.")


@act("math.algebra.inequalities", 2, "solve an inequality")
def solve_inequality(r):
    a, b, d, edge = r.randrange(2, 9), r.randrange(-12, 13), r.randrange(2, 9), r.randrange(-9, 10)
    k = a - d
    if k >= 0 or not b or not edge:
        return None
    e = k * edge + b
    if not e:
        return None
    ge = r.random() < .5
    s = ["\\ge", "\\le"] if ge else ["\\le", "\\ge"]
    T = lambda sym, v: f"$x {sym} {num(v)}$"  # noqa: E731
    fits = {x for x in range(-60, 61) if (a * x + b >= d * x + e if ge else a * x + b <= d * x + e)}
    rows = [(T(s[1], edge), lambda x: x <= edge if ge else x >= edge, ""), (T(s[0], edge), lambda x: x >= edge if ge else x <= edge, "Forgets to flip the sign when dividing by a negative number."), (T(s[1], -edge), lambda x: x <= -edge if ge else x >= -edge, "Has the right direction but the wrong sign."), (T(s[0], -edge), lambda x: x >= -edge if ge else x <= -edge, "Has the wrong direction and the wrong sign."), (T(s[1], b - e), lambda x: x <= b - e if ge else x >= b - e, f"Forgets to divide by {d - a}.")]
    return Q(f"Which of the following describes all solutions of ${lin(a, b)} {s[0]} {lin(d, e)}$?", rows[0][0], only({t for t, f, _ in rows if {x for x in range(-60, 61) if f(x)} == fits}), wrong=[(t, w) for t, _, w in rows[1:]],
             step=f"Collect terms: ${lin(k, 0)} {s[0]} {num(e - b)}$.", trap="Dividing both sides by a negative number reverses the inequality sign.", full=f"Divide by ${k}$ and flip the sign: $x {s[1]} {num(edge)}$. Test $x = 0$ in the original to be sure.", how="Solved it, then checked every integer from -60 to 60.")


@act("math.functions.notation", 3, "put one function inside another")
def composed_functions(r):
    a, b, k = r.randrange(2, 6), r.choice([-5, -4, -3, -2, -1, 1, 2, 3, 4, 5]), r.choice([-7, -4, -3, -1, 1, 2, 3, 5, 6])
    f, g = (lambda x: x * x + k), (lambda x: a * x + b)
    P = lambda cs: f"${poly(cs)}$"  # noqa: E731
    ev = lambda cs: (lambda x: cs[0] * x * x + cs[1] * x + cs[2])  # noqa: E731
    rows = [([a * a, 2 * a * b, b * b + k], ""), ([a * a, 0, b * b + k], "Squares each term on its own and loses the middle term."), ([a, 0, a * k + b], "Puts $f$ inside $g$, which is the other order."), ([a, 2 * a * b, b * b + k], f"Forgets to square the {a}."), ([a * a, a * b, b * b + k], "Has only half of the middle term."), ([a * a, 2 * a * b, b * b], f"Leaves off the ${num(k)}$.")]
    return Q(f"If $f(x) = x^2 {signed(k)}$ and $g(x) = {lin(a, b)}$, which of the following expressions is equal to $f(g(x))$?", P(rows[0][0]), only({P(cs) for cs, _ in rows if same(lambda x: f(g(x)), ev(cs))}), wrong=[(P(cs), w) for cs, w in rows[1:]],
             step=f"Put all of $g(x)$ where $x$ was: $({lin(a, b)})^2 {signed(k)}$.", trap=f"$({lin(a, b)})^2$ has a middle term, ${num(2 * a * b)}x$.", full=f"$({lin(a, b)})^2 = {poly([a * a, 2 * a * b, b * b])}$. Then ${b * b} {signed(k)} = {num(b * b + k)}$, which gives {P(rows[0][0])}.", how="Expanded the square, then checked every choice at seven values of x.")


@act("math.functions.sequences", 3, "geometric sequences")
def geometric_term(r):
    first, q, n = r.choice([2, 3, 4, 5, 6, 8, 12, 16, 24, 32, 48, 64, 81, 96]), r.choice([F(2), F(3), F(1, 2), F(3, 2), F(-2), F(-3), F(-1, 2)]), r.choice([5, 6, 7])
    seq = [F(first)]
    while len(seq) < n:
        seq.append(seq[-1] * q)
    if any(v.denominator > 1 for v in seq[:3]) or seq[-1].denominator > 8 or abs(seq[-1]) > 6000:
        return None
    return Q(f"The first 3 terms of a geometric sequence are ${num(seq[0])}$, ${num(seq[1])}$, and ${num(seq[2])}$. What is the {ordinal(n)} term?", first * q ** (n - 1), seq[-1], show=m, shuffle=True,
             wrong=[(first * q**n, "Goes one term too far."), (seq[-2], "Stops one term early."), (first + (n - 1) * (seq[1] - first), "Adds the same number each time, as in an arithmetic sequence."), (-seq[-1], "Has the wrong sign."), (first * q * (n - 1), "Multiplies by the number of steps instead of repeating the multiplication."), (q ** (n - 1), "Leaves out the first term.")],
             step=f"Each term is the one before times ${num(q)}$.", trap=f"The {ordinal(n)} term takes {n - 1} multiplications, not {n}.", full=f"${num(first)} \\times ({num(q)})^{n - 1} = {num(seq[-1])}$. In full: {', '.join(m(v) for v in seq)}.", how="Used the formula, then checked by writing out the terms.")


@act("math.number.exponents", 2, "powers of a product")
def power_of_a_product(r):
    a, p, q, n = r.choice([-3, -2, 2, 3, 4, 5]), r.randrange(2, 7), r.randrange(1, 6), r.choice([2, 3])
    if a == 2 and n == 2:
        return None
    M = lambda k, i, j: f"${'' if k == 1 else k}{pw('x', i)}{pw('y', j) if j > 1 else 'y'}$"  # noqa: E731
    X, Y = 7, 11
    val = (a * X**p * Y**q) ** n
    rows = [((a**n, p * n, q * n), ""), ((a * n, p * n, q * n), f"Multiplies ${a}$ by {n} instead of raising it to that power."), ((a, p * n, q * n), f"Forgets to raise ${a}$ to the power."), ((a**n, p + n, q + n), "Adds the exponents. A power of a power multiplies them."), ((a**n, p**n, q**n), "Raises the exponents to the power."), ((-(a**n), p * n, q * n), "Has the wrong sign."), ((a * n, p + n, q + n), "Adds the exponents and multiplies the number.")]
    return Q(f"For all $x$ and $y$, $({a}{pw('x', p)}{pw('y', q) if q > 1 else 'y'})^{n} =$ ?", M(*rows[0][0]), only({M(*t) for t, _ in rows if t[0] * X ** t[1] * Y ** t[2] == val}), wrong=[(M(*t), w) for t, w in rows[1:]],
             step=f"Raise each factor to the power {n}: ${par(a)}^{n}$, $({pw('x', p)})^{n}$ and $({pw('y', q) if q > 1 else 'y'})^{n}$.", trap="The number in front gets the power too.", full=f"${par(a)}^{n} = {a**n}$. Multiply the exponents: ${p} \\times {n} = {p * n}$ and ${q} \\times {n} = {q * n}$. The result is {M(*rows[0][0])}.", how="Used the power rules, then checked each choice with x = 7 and y = 11.")


@act("math.functions.notation", 3, "where a rational function is undefined")
def undefined_values(r):
    p, q, t = r.sample([x for x in range(-9, 10) if x], 3)
    if p + q == 0:
        return None
    bad = [x for x in range(-50, 51) if x * x - (p + q) * x + p * q == 0]
    S = lambda u, v: f"${num(min(u, v))}$ and ${num(max(u, v))}$"  # noqa: E731
    return Q(f"For what values of $x$ is ${fr(lin(1, -t), poly([1, -p - q, p * q]))}$ undefined?", S(p, q), S(*bad),
             wrong=[(S(-p, -q), "Has the wrong signs. A factor of $x - a$ is zero at $a$."), (f"${num(t)}$ only", "That makes the top zero, so the value is 0, not undefined."), (S(p, t), "Mixes a zero of the top with a zero of the bottom."), (S(q, t), "Mixes a zero of the top with a zero of the bottom."), (S(p + q, p * q) if p + q != p * q else None, "Uses the numbers in the equation, not its solutions.")],
             step=f"A fraction is undefined when its bottom is 0: $({lin(1, -p)})({lin(1, -q)}) = 0$.", trap="The top does not matter here. A zero on top just makes the whole thing 0.", full=f"The bottom is 0 at $x = {num(p)}$ and at $x = {num(q)}$.", how="Factored the bottom, then checked every integer from -50 to 50.")


@act("math.algebra.linear", 2, "a sum of consecutive or related parts")
def cut_into_pieces(r):
    k, d, x = r.choice([2, 3, 4]), r.randrange(2, 12), r.randrange(4, 30)
    t = x + k * x + (x + d)
    thing, unit = r.choice([("A rope", "feet"), ("A board", "inches"), ("A ribbon", "centimeters")])
    ask = r.choice(["shortest", "longest"])
    parts = [x, k * x, x + d]
    fx = F(t - d, k + 2)
    return Q(f"{thing} {t} {unit} long is cut into 3 pieces. The second piece is {k} times as long as the first, and the third is {d} {unit} longer than the first. How long, in {unit}, is the {ask} piece?", fx if ask == "shortest" else max(k * fx, fx + d), only((min, max)[ask == "longest"](a, k * a, a + d) for a in range(1, 200) if a + k * a + a + d == t),
             wrong=[(x, "The length of the first piece."), (k * x, "The length of the second piece."), (x + d, "The length of the third piece."), (F(t, 3), "Assumes the pieces are equal."), (F(t, k + 2), f"Leaves out the {d} extra {unit}."), (F(t + d, k + 2), f"Adds the {d} to the total instead of subtracting it."), (F(t - d, k + 1), "Leaves out one of the pieces."), *near(min(parts) if ask == "shortest" else max(parts))],
             step=f"Call the first piece $x$: $x + {k}x + (x + {d}) = {t}$.", trap="Solving gives the first piece. Check whether the question wants that one.", full=f"${k + 2}x = {t - d}$, so $x = {x}$. The pieces are {x}, {k * x} and {x + d}.", how="Solved for the first piece, then checked every whole-number length.")


# ---- geometry ----
@act("math.geometry.coordinate", 2, "work back from a midpoint")
def other_endpoint(r):
    mx, my, ax, ay = r.randrange(-6, 9), r.randrange(-6, 9), r.randrange(-9, 10), r.randrange(-9, 10)
    if ax == mx or ay == my:
        return None
    P = lambda a, b: f"$({num(a)}, {num(b)})$"  # noqa: E731
    bx, by = 2 * mx - ax, 2 * my - ay
    return Q(f"The midpoint of $\\overline{{AB}}$ is {P(mx, my)}, and $A$ is at {P(ax, ay)}. What are the coordinates of $B$?", P(bx, by), only(P(u, v) for u, v in product(range(-40, 41), repeat=2) if F(ax + u, 2) == mx and F(ay + v, 2) == my),
             wrong=[(P(F(ax + mx, 2), F(ay + my, 2)), "The midpoint of $A$ and the midpoint."), (P(mx - ax, my - ay), "The move from $A$ to the midpoint, not the point it leads to."), (P(2 * ax - mx, 2 * ay - my), "Goes past $A$ instead of past the midpoint."), (P(ax + mx, ay + my), "Adds the coordinates."), (P(bx, -by) if by else None, "Loses a sign on the $y$-coordinate."), (P(-bx, by) if bx else None, "Loses a sign on the $x$-coordinate.")],
             step=f"From $A$ to the midpoint is ${num(mx - ax)}$ across and ${num(my - ay)}$ up. Do the same again.", trap="The midpoint is given, so do not average. Go the same distance past it.", full=f"$({num(mx)} {signed(mx - ax)}, {num(my)} {signed(my - ay)}) = ({num(bx)}, {num(by)})$.", how="Repeated the move, then checked every whole-number point.")


@act("math.geometry.coordinate", 2, "distance formula")
def how_far_apart(r):
    dx, dy = r.randrange(1, 10), r.randrange(1, 10)
    x1, y1 = r.randrange(-6, 6), r.randrange(-6, 6)
    if dx == dy or r.random() < .5:
        dx = -dx
    n = dx * dx + dy * dy
    T = lambda s: f"${s}$"  # noqa: E731
    big = next(k for k in range(20, 0, -1) if n % (k * k) == 0)
    alt = num(big) if n == big * big else ("" if big == 1 else str(big)) + f"\\sqrt{{{n // (big * big)}}}"
    return Q(f"What is the distance, in coordinate units, between $({x1}, {y1})$ and $({x1 + dx}, {y1 + dy})$ in the standard $(x, y)$ coordinate plane?", T(surd(n)), T(alt),
             wrong=[(T(num(abs(dx) + abs(dy))), "Adds the two distances. That is the path along the grid."), (T(num(n)), "Forgets to take the square root."), (T(surd(abs(dx * dx - dy * dy)) if dx * dx != dy * dy else "0"), "Subtracts the squares."), (T(surd(abs(dx) + abs(dy))), "Takes the root of the sum without squaring first."), (T(surd((2 * x1 + dx) ** 2 + (2 * y1 + dy) ** 2) if (2 * x1 + dx, 2 * y1 + dy) != (0, 0) else "1"), "Adds the coordinates instead of subtracting.")],
             step=f"The points are {abs(dx)} apart across and {abs(dy)} apart up. Use the Pythagorean theorem.", trap="Subtracting a negative coordinate adds.", full=f"${abs(dx)}^2 + {abs(dy)}^2 = {n}$, so the distance is ${surd(n)}$.", how="Used the distance formula, then simplified the root a second way.")


@act("math.geometry.trig", 2, "choose the right trig ratio")
def ladder_or_ramp(r):
    deg, L = r.randrange(24, 74), r.randrange(8, 60)
    from math import cos, radians, sin, tan
    form, what = r.choice([("opp-hyp", f"A {L}-foot ladder leans against a wall and makes a {deg}° angle with level ground. How many feet above the ground does it touch the wall?"), ("adj-hyp", f"A {L}-foot ladder leans against a wall and makes a {deg}° angle with level ground. How many feet from the wall is the foot of the ladder?"), ("opp-adj", f"From a point on level ground {L} feet from the base of a tree, the angle up to the top of the tree is {deg}°. How many feet tall is the tree?"), ("hyp-opp", f"A straight ramp makes a {deg}° angle with level ground and rises {L} feet. How many feet long is the ramp?")])
    t = radians(deg)
    E = {f"${L}\\sin {deg}°$": L * sin(t), f"${L}\\cos {deg}°$": L * cos(t), f"${L}\\tan {deg}°$": L * tan(t), f"$\\frac{{{L}}}{{\\sin {deg}°}}$": L / sin(t), f"$\\frac{{{L}}}{{\\cos {deg}°}}$": L / cos(t)}
    k = list(E)
    key = {"opp-hyp": k[0], "adj-hyp": k[1], "opp-adj": k[2], "hyp-opp": k[3]}[form]
    # Second method: build the triangle and measure it.
    leg = {"opp-hyp": abs(L * complex(cos(t), sin(t)) - L * cos(t)), "adj-hyp": L * sin(radians(90 - deg)), "opp-adj": L * sin(t) / sin(radians(90 - deg)), "hyp-opp": abs(complex(L / tan(t), L))}[form]
    if len({round(v, 3) for v in E.values()}) < 5:
        return None
    a, b = {"opp-hyp": ("opposite", "hypotenuse"), "adj-hyp": ("adjacent", "hypotenuse"), "opp-adj": ("opposite", "adjacent"), "hyp-opp": ("hypotenuse", "opposite")}[form]
    why = ["Sine uses the opposite side and the hypotenuse.", "Cosine uses the adjacent side and the hypotenuse.", "Tangent uses the opposite side and the adjacent side.", "Dividing by sine finds the hypotenuse from the opposite side.", "Dividing by cosine finds the hypotenuse from the adjacent side."]
    return Q(what, key, only(x for x, v in E.items() if abs(v - leg) < 1e-9), wrong=[(x, w) for x, w in zip(k, why)],
             step=f"From the {deg}° angle, you want the {a} and you know the {b}.".replace("opposite", "opposite side").replace("adjacent", "adjacent side"), trap="Sketch it and label the sides from the angle first. The ladder or ramp is always the longest side." if form != "opp-adj" else "The distance along the ground is the adjacent side, not the hypotenuse.", full=f"{'Sine is opposite over hypotenuse' if form in ('opp-hyp', 'hyp-opp') else 'Cosine is adjacent over hypotenuse' if form == 'adj-hyp' else 'Tangent is opposite over adjacent'}, so the length is {key}.", how="Chose the ratio, then checked by measuring a triangle with that angle.")


@act("math.essential.measurement", 2, "split a shape into rectangles")
def l_shaped_room(r):
    W, H, w, h = r.randrange(10, 26), r.randrange(8, 22), r.randrange(3, 10), r.randrange(3, 8)
    if W - w < 3 or H - h < 3:
        return None
    ask = r.choice(["area", "perimeter"])
    pts = [(0, 0), (W, 0), (W, H - h), (W - w, H - h), (W - w, H), (0, H)]
    shoe = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) // 2
    walk = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:] + pts[:1]))
    area, per = W * H - w * h, 2 * (W + H)
    names = "ABCDEF"
    return Q(f"The figure shows the floor of a room. All angles are right angles, and lengths are in feet. What is the {ask} of the floor, in {'square ' if ask == 'area' else ''}feet?", area if ask == "area" else per, shoe if ask == "area" else walk,
             figure={"kind": "geometry", "points": {n: list(p) for n, p in zip(names, pts)}, "polygons": [{"points": list(names), "fill": "quiet"}], "segments": [{"ends": ["A", "B"], "label": str(W)}, {"ends": ["C", "D"], "label": str(w)}, {"ends": ["D", "E"], "label": str(h)}, {"ends": ["F", "A"], "label": str(H)}], "marks": [{"point": n, "label": False} for n in names]},
             wrong=[(W * H, "The full rectangle, with the missing corner left in."), (area + 2 * w * h, "Adds the corner instead of taking it away."), (per - 2 * (w + h), "Takes the corner off the perimeter. The path around it is just as long."), (W + H + w + h, "Adds only the four numbers printed."), (per, "The perimeter, not the area."), (area, "The area, not the perimeter."), (W * (H - h), "Finds only the lower rectangle."), (per + 2 * h, "Counts the notch twice."), (area - w, "An arithmetic slip.")],
             step=f"Take the {w} by {h} corner out of a {W} by {H} rectangle." if ask == "area" else "Push the two inner walls out to the corner. The distance around does not change.", trap="Find the two missing side lengths before you add." if ask == "perimeter" else "The missing corner is not part of the floor.", full=f"{W} × {H} − {w} × {h} = {W * H} − {w * h} = {area}." if ask == "area" else f"The two unlabeled sides are {W} − {w} = {W - w} and {H} − {h} = {H - h}. All six add to {per}, the same as 2({W} + {H}).", how="Took out the corner, then checked from the coordinates of the six corners.")


@act("math.geometry.circles", 2, "write the equation of a circle")
def equation_of_a_circle(r):
    h, k, rad = r.choice([x for x in range(-8, 9) if x]), r.choice([x for x in range(-8, 9) if x]), r.randrange(2, 12)
    if abs(h) == abs(k):
        return None
    E = lambda a, b, n: f"$({lin(1, -a)})^2 + ({lin(1, -b, 'y')})^2 = {n}$"  # noqa: E731
    rows = [((h, k, rad * rad), ""), ((-h, -k, rad * rad), "Has the signs backward. The center makes each square zero."), ((h, k, rad), "Forgets to square the radius."), ((-h, -k, rad), "Has the signs backward and does not square the radius."), ((k, h, rad * rad), "Swaps the coordinates of the center."), ((h, k, 2 * rad), "Doubles the radius instead of squaring it.")]
    pts = [(h + rad, k), (h, k - rad), (h - rad, k)]
    return Q(f"In the standard $(x, y)$ coordinate plane, what is an equation of the circle with center $({h}, {k})$ and radius {rad} coordinate units?", E(*rows[0][0]), only({E(*t) for t, _ in rows if all((x - t[0]) ** 2 + (y - t[1]) ** 2 == t[2] for x, y in pts)}), wrong=[(E(*t), w) for t, w in rows[1:]],
             step="Use $(x - h)^2 + (y - k)^2 = r^2$.", trap="A negative coordinate in the center turns into a plus sign in the equation.", full=f"With $h = {h}$, $k = {k}$ and $r = {rad}$, the equation is {E(*rows[0][0])}.", how="Used the standard form, then checked three points on the circle.")


@act("math.geometry.triangles", 3, "30-60-90 triangles")
def special_triangle(r):
    s = r.randrange(2, 16)
    give, want = r.choice([("hyp", "long"), ("short", "long"), ("hyp", "short"), ("long", "hyp"), ("long", "short"), ("short", "hyp")])
    side = {"short": (s, 1), "long": (s, 3), "hyp": (2 * s, 1)}
    T = lambda t: f"${surd(t[1], t[0])}$"  # noqa: E731
    sq = {"short": s * s, "long": 3 * s * s, "hyp": 4 * s * s}
    other = {"short": sq["hyp"] - sq["long"], "long": sq["hyp"] - sq["short"], "hyp": sq["short"] + sq["long"]}[want]
    name = {"short": "the side opposite the 30° angle", "long": "the side opposite the 60° angle", "hyp": "the hypotenuse"}
    g, w = side[give], side[want]
    return Q(f"In a triangle with angles of 30°, 60°, and 90°, {name[give]} is {T(g)} inches long. How long, in inches, is {name[want]}?", T(w), f"${surd(other)}$",
             wrong=[(T((2 * s, 1)), "The hypotenuse."), (T((s, 3)), "The side opposite 60°."), (T((s, 1)), "The side opposite 30°."), (T((s, 2)), "Uses $\\sqrt{2}$, which belongs to the 45-45-90 triangle."), (T((2 * s, 3)), "Doubles and multiplies by $\\sqrt{3}$."), (T((4 * s, 1)), "Doubles the hypotenuse."), (T((3 * s, 1)), "Multiplies by 3, not by $\\sqrt{3}$.")],
             step=f"The sides are in the ratio $1 : \\sqrt{{3}} : 2$, and the shortest side here is {s}.", trap="The $\\sqrt{3}$ goes with the 60° angle and the 2 goes with the 90° angle.", full=f"The three sides are {s}, ${surd(3, s)}$ and {2 * s}. So the answer is {T(w)}.", how="Used the side ratio, then checked with the Pythagorean theorem.")


@act("math.functions.trig_functions", 3, "amplitude and period")
def wave_shape(r):
    a, b, k = r.choice([2, 3, 4, 5, 6]), r.choice([2, 3, 4, 5, 6, 8]), r.choice([-5, -4, -3, -2, 1, 2, 3, 4, 5])
    if a == b:
        return None
    ask = r.choice(["period", "max", "min"])
    P = lambda v: "$" + (num(v) if ask != "period" else (f"{'' if v == 1 else num(v)}\\pi" if F(v).denominator == 1 else f"\\frac{{{'' if F(v).numerator == 1 else F(v).numerator}\\pi}}{{{F(v).denominator}}}")) + "$"  # noqa: E731
    key = {"period": F(2, b), "max": F(k + a), "min": F(k - a)}[ask]
    # sin runs from -1 to 1 and repeats when its angle grows by 2 pi: step the angle in units of pi/2.
    wave = [0, 1, 0, -1]
    chk = {"period": next(F(n, 2 * b) for n in range(1, 40) if n % 4 == 0), "max": F(max(a * v + k for v in wave)), "min": F(min(a * v + k for v in wave))}[ask]
    pool = [(F(2 * b), "Multiplies $2\\pi$ by the number instead of dividing."), (F(b), "Reads the number in front of $x$ as the period."), (F(2), "The period of plain $\\sin x$."), (F(1, b), "Divides $\\pi$ by the number, not $2\\pi$."), (F(2, a), "Uses the number in front of the sine.")] if ask == "period" else [(F(a), "The amplitude. The graph is also shifted up or down."), (F(k), "The middle of the wave."), (F(k + b), "Uses the number in front of $x$."), (F(k - a if ask == "max" else k + a), f"The {'least' if ask == 'max' else 'greatest'} value."), (F(a * b + k), "Multiplies by the number in front of $x$."), (F(k + 1 if ask == "max" else k - 1), "Leaves out the amplitude.")]
    return Q(f"What is the {({'period': 'period', 'max': 'maximum value', 'min': 'minimum value'})[ask]} of the function $y = {a}\\sin({b}x) {signed(k)}$?", key, chk, show=P, wrong=pool,
             step="The number in front of $x$ sets the period: $\\frac{2\\pi}{b}$." if ask == "period" else "Sine runs from $-1$ to $1$, so multiply by the amplitude and then shift.", trap="A larger number in front of $x$ makes the wave repeat sooner, so the period gets shorter." if ask == "period" else "Do not stop at the amplitude. The number at the end moves the whole graph.", full=f"$\\frac{{2\\pi}}{{{b}}}$ is {P(key)}." if ask == "period" else f"${a} \\times {'(-1)' if ask == 'min' else 1} {signed(k)} = {num(key)}$.", how="Read it from the formula, then checked by stepping through one full wave.")


@act("math.geometry.triangles", 2, "angles of a polygon")
def interior_angle(r):
    n = r.choice([5, 6, 8, 9, 10, 12, 15, 18, 20, 24])
    back = r.random() < .4
    ang = F((n - 2) * 180, n)
    if back:
        return Q(f"Each interior angle of a regular polygon measures {num(ang)}°. How many sides does the polygon have?", F(360) / (180 - ang), only(k for k in range(3, 80) if F((k - 2) * 180, k) == ang), wrong=[(F(n - 2), "The number of triangles it splits into, not the number of sides."), (F(n + 2), "Adds 2 instead of accounting for it once."), (180 - ang, "The size of an outside angle."), (F(2 * n), "Doubles the answer."), *near(F(n))],
                 step=f"Each outside angle is 180° − {num(ang)}° = {num(180 - ang)}°, and they add to 360°.", trap="Outside angles always add to 360°, whatever the number of sides.", full=f"360 ÷ {num(180 - ang)} = {n}.", how="Used the outside angles, then checked the inside-angle formula for every polygon up to 79 sides.")
    return Q(f"What is the measure of each interior angle of a regular polygon with {n} sides?", ang, 180 - F(360, n), show=lambda v: f"{num(v)}°", wrong=[(F(360, n), "The outside angle."), (F((n - 1) * 180, n), "Uses $n - 1$ triangles instead of $n - 2$."), (F((n - 2) * 180), "The sum of all the inside angles."), (F((n - 2) * 180, n - 1), "Divides by the wrong number of angles."), (F(180, n), "Divides 180 by the number of sides."), (ang + 5, "An arithmetic slip."), (ang - 5, "An arithmetic slip.")],
             step=f"The angles add to $({n} - 2) \\times 180° = {(n - 2) * 180}°$.", trap="Divide the total by the number of sides at the end. Do not stop at the sum.", full=f"{(n - 2) * 180} ÷ {n} = {num(ang)}°.", how="Used the angle sum, then checked with the outside angle.")


# ---- number, quantity and statistics ----
@act("math.number.complex", 3, "multiply complex numbers")
def complex_product(r):
    a, b, p, q = (r.choice([-6, -5, -4, -3, -2, 2, 3, 4, 5, 6]) for _ in range(4))
    z = complex(a, b) * complex(p, q)
    I = lambda x, y: f"${two(x, y, '@', 'i').replace('@', '')}$" if abs(x) != 1 else f"${x} {'-' if y < 0 else '+'} {'' if abs(y) == 1 else abs(y)}i$"  # noqa: E731,E741
    re_, im = a * p - b * q, a * q + b * p
    if not re_ or not im:
        return None
    return Q(f"For $i^2 = -1$, $({I(a, b)[1:-1]})({I(p, q)[1:-1]}) =$ ?", I(re_, im), I(int(z.real), int(z.imag)),
             wrong=[(I(a * p + b * q, im) if a * p + b * q else None, "Uses $i^2 = 1$ instead of $-1$."), (I(a * p, b * q), "Multiplies only the matching parts."), (I(re_, -im), "Has the wrong sign on the $i$ term."), (I(re_, a * q - b * p) if a * q != b * p else None, "Subtracts the two middle terms."), (I(a + p, b + q) if a + p and b + q else None, "Adds the two numbers."), (I(-re_, im), "Has the wrong sign on the real part.")],
             step="Multiply all four pairs, then replace $i^2$ with $-1$.", trap="The $i^2$ term becomes a real number, and its sign flips.", full=f"${a * p} {signed(a * q)}i {signed(b * p)}i {signed(b * q)}i^2$. The last term is ${num(-b * q)}$, so the product is {I(re_, im)}.", how="Multiplied it out, then checked with the computer's own complex numbers.")


@act("math.number.matrices_vectors", 3, "multiply matrices row by column")
def matrix_entry(r):
    A, B = ([[r.randrange(-4, 7) for _ in range(2)] for _ in range(2)] for _ in range(2))
    M = lambda t: "\\begin{bmatrix} " + " \\\\ ".join(" & ".join(map(str, row)) for row in t) + " \\end{bmatrix}"  # noqa: E731
    i, j = r.randrange(2), r.randrange(2)
    key = A[i][0] * B[0][j] + A[i][1] * B[1][j]
    cols = list(zip(*B))
    if not key:
        return None
    return Q(f"If $A = {M(A)}$ and $B = {M(B)}$, what is the entry in row {i + 1}, column {j + 1} of the product $AB$?", key, sum(x * y for x, y in zip(A[i], cols[j])), show=m,
             wrong=[(A[i][j] * B[i][j], "Multiplies the two entries in that spot. Matrices do not multiply that way."), (A[i][j] + B[i][j], "Adds the two entries in that spot."), (B[i][0] * A[0][j] + B[i][1] * A[1][j], "Finds the entry of $BA$. The order matters."), (A[i][0] * B[j][0] + A[i][1] * B[j][1], "Uses a row of $B$ instead of a column."), (A[i][0] * B[0][j], "Uses only the first pair."), (A[i][1] * B[1][j], "Uses only the second pair."), *near(key)],
             step=f"Match row {i + 1} of $A$ with column {j + 1} of $B$.", trap="Go across the row in the first matrix and down the column in the second.", full=f"${num(A[i][0])} \\times {par(B[0][j])} + {par(A[i][1])} \\times {par(B[1][j])} = {num(key)}$.", how="Multiplied the row by the column, then checked by turning B on its side.")


@act("math.essential.rates_percents", 1, "find the whole from a percent")
def percent_of_what(r):
    p, w, q = r.choice([5, 10, 15, 20, 25, 30, 35, 40, 60, 75, 80]), r.randrange(20, 400, 20), r.choice([15, 20, 25, 30, 45, 50, 60, 70])
    part, key = F(p * w, 100), F(q * w, 100)
    if p == q or part.denominator > 1 or key.denominator > 1:
        return None
    return Q(f"If {p}% of a number is {num(part)}, what is {q}% of the number?", part * q / p, only(F(n * q, 100) for n in range(1, 2000) if n * p == 100 * part),
             wrong=[(F(w), "The number itself."), (part * q / 100, f"Takes {q}% of {num(part)}."), (part * p / q, "Sets up the ratio upside down."), (part + q - p, "Adds the difference in the percents."), (part * p / 100, f"Takes {p}% of {num(part)}."), (key * 2, "Doubles the answer."), *near(key)],
             step=f"Find the number first: {num(part)} ÷ {dec(F(p, 100))} = {w}.", trap=f"The {q}% is of the whole number, not of {num(part)}.", full=f"The number is {w}, and {q}% of {w} is {num(key)}.", how="Scaled one percent to the other, then checked every whole number.")


@act("math.statistics.probability", 3, "expected value")
def expected_value(r):
    vals = sorted(r.sample(range(0, 11), 4))
    ws = [r.randrange(1, 6) for _ in range(4)]
    if sum(ws) != 10 or 0 not in vals and r.random() < .3:
        return None
    ps = [F(w, 10) for w in ws]
    key = sum(v * p for v, p in zip(vals, ps))
    flat = [v for v, w in zip(vals, ws) for _ in range(w)]
    if key == F(sum(vals), 4):
        return None
    return Q("The table shows the probability distribution of $X$, the number of points scored on one spin of a wheel. What is the expected value of $X$?", key, F(sum(flat), 10), show=dec, ok=lambda v: F(v).denominator in (1, 2, 4, 5, 10, 20),
             figure={"kind": "table", "columns": ["X", *map(str, vals)], "rows": [["P(X)", *[dec(p, 1) for p in ps]]]},
             wrong=[(F(sum(vals), 4), "Averages the four values and ignores how likely each one is."), (key / 4, "Divides by 4 at the end. The probabilities already do that."), (F(vals[ws.index(max(ws))]), "The most likely value."), (F(sum(vals)), "Adds the values."), (F(flat[4] + flat[5], 2), "The middle value."), (key + F(1, 2), "An arithmetic slip."), (key - F(1, 2), "An arithmetic slip.")],
             step="Multiply each value by its probability and add.", trap="Do not divide by the number of values. The probabilities already add to 1.", full=" + ".join(f"{v}({dec(p, 1)})" for v, p in zip(vals, ps)) + f" = {dec(key)}.", how="Weighted by probability, then checked with ten equally likely spins.")


@act("math.statistics.counting", 1, "multiply the choices")
def make_a_meal(r):
    a, b, d = r.randrange(3, 9), r.randrange(2, 7), r.randrange(2, 6)
    kind, x, y, z = r.choice([("lunch special", "sandwich", "soup", "drink"), ("outfit", "shirt", "hat", "scarf"), ("bouquet", "rose color", "ribbon", "vase")])
    pl = lambda n, w: f"{n} {w + ('es' if w[-2:] == 'ch' else 's')}"  # noqa: E731
    skip = r.random() < .5
    e = 1 if skip else 0
    return Q(f"{'An' if kind[0] in 'aeiou' else 'A'} {kind} is made up of 1 {x}, 1 {y}, and 1 {z}{', except that the ' + z + ' may be left out' if skip else ''}. There are {pl(a, x)}, {pl(b, y)}, and {pl(d, z)} to choose from. How many different {kind}s are possible?", a * b * (d + e), len({(i, j, k) for i in range(a) for j in range(b) for k in range(-e, d)}),
             wrong=[(a + b + d, "Adds the choices instead of multiplying."), (a * b * d if skip else a * b * (d + 1), f"Does not count the ones with no {z}." if skip else f"Counts ones with no {z}, which are not allowed."), (a * b, f"Leaves out the {z}."), (a * b + d, "Multiplies two of the numbers and adds the third."), (a * b * d * 2, "Counts each one twice."), (a * b * (d + e) + a, "An arithmetic slip."), (a * b * (d + e) - b, "An arithmetic slip.")],
             step=f"Multiply the number of choices at each step: {a} × {b} × {d + e}.", trap=f"Leaving out the {z} is one more choice, so count {d + 1}, not {d}." if skip else "Each choice can go with every other one, so multiply. Do not add.", full=f"{a} × {b} × {d + e} = {a * b * (d + e)}.", how="Multiplied the choices, then checked by listing them all.")


@act("math.essential.average_median", 2, "the score you need for an average")
def score_needed(r):
    n, goal = r.choice([4, 5]), r.randrange(78, 95)
    xs = [r.randrange(65, 99) for _ in range(n - 1)]
    key = n * goal - sum(xs)
    who, she, her = people(r)[0]
    if not 60 <= key <= 100 or key == goal:
        return None
    avg = F(sum(xs), n - 1)
    return Q(f"{who} scored {', '.join(map(str, xs[:-1]))}, and {xs[-1]} on {her} first {n - 1} tests. What score does {she} need on the {ordinal(n)} test for the average of all {n} to be exactly {goal}?", key, only(x for x in range(0, 101) if F(sum(xs) + x, n) == goal),
             wrong=[(goal, "The average itself."), (2 * goal - int(avg) if avg.denominator == 1 else round(2 * goal - avg), "Averages the old average with the new score, as if they counted equally."), (n * goal - sum(xs) - 5, "An arithmetic slip."), (key + 5, "An arithmetic slip."), (round(avg), "The average so far."), (min(100, key + 3), "An arithmetic slip."), (key - 3, "An arithmetic slip.")],
             step=f"The {n} scores must add to {n} × {goal} = {n * goal}.", trap="The new test counts once. The earlier average counts for all the earlier tests.", full=f"The first {n - 1} add to {sum(xs)}, so the last must be {n * goal} − {sum(xs)} = {key}.", how="Worked from the total, then checked every score from 0 to 100.")


@act("math.number.exponents", 2, "scientific notation")
def compare_in_powers(r):
    a, b, p, q = r.choice([12, 15, 18, 24, 32, 36, 42, 45, 48, 56, 63, 64, 72]), r.choice([2, 3, 4, 5, 6, 7, 8, 9]), 0, r.randrange(2, 6)
    p = q + r.randrange(3, 8)
    lead = F(a, 10) / b
    if F(a, b).denominator > 1:
        return None
    e = p - q
    while lead < 1:
        lead, e = lead * 10, e - 1
    S = lambda t: f"${dec(t[0])} \\times 10^{{{t[1]}}}$"  # noqa: E731
    big, small = F(a, 10) * 10**p, F(b) * 10**q
    ratio, k = big / small, 0
    while ratio >= 10:
        ratio, k = ratio / 10, k + 1
    while ratio < 1:
        ratio, k = ratio * 10, k - 1
    A, B = r.choice([("The mass of a ship", "the mass of a car"), ("The distance to a comet", "the length of a railway"), ("The number of cells in a sample", "the number in a smaller one")])
    return Q(f"{A} is ${dec(F(a, 10))} \\times 10^{{{p}}}$ {'kilograms' if 'mass' in A else 'kilometers' if 'distance' in A else 'cells'}, and {B} is ${b} \\times 10^{{{q}}}$ {'kilograms' if 'mass' in A else 'kilometers' if 'distance' in A else 'cells'}. The first is how many times the second?", (lead, e), (ratio, k), show=S,
             wrong=[((lead, p + q), "Adds the exponents. Division subtracts them."), ((lead, e + 1), "One power of ten too many."), ((lead, e - 1), "One power of ten too few."), ((F(a * b, 100) if a * b >= 100 else F(a * b, 10), p + q + 1), "Multiplies instead of dividing."), ((lead, e + 2), "Two powers of ten too many.")],
             step=f"Divide the front numbers and subtract the exponents: ${dec(F(a, 10))} \\div {b}$ and ${p} - {q}$.", trap="If the front number drops below 1, move the decimal point and lower the exponent by 1.", full=f"${dec(F(a, 10))} \\div {b} = {dec(F(a, 10) / b)}$ and $10^{{{p}}} \\div 10^{{{q}}} = 10^{{{p - q}}}$. That is {S((lead, e))}.", how="Divided by parts, then checked with the full numbers.")


@act("math.essential.number_forms", 2, "greatest common factor in context")
def largest_equal_share(r):
    g, a, b = r.randrange(4, 19), r.randrange(2, 8), r.randrange(3, 10)
    if gcd(a, b) > 1 or a == b:
        return None
    x, y = g * a, g * b
    t, i, j = r.choice([("gift bags", "pencils", "stickers"), ("snack packs", "crackers", "grapes"), ("kits", "bolts", "washers")])
    slow = max(k for k in range(1, x + 1) if x % k == 0 and y % k == 0)
    small = next((d for d in range(2, g) if g % d == 0), 1)
    return Q(f"A volunteer has {x} {i} and {y} {j} and wants to make identical {t} with nothing left over. What is the greatest number of {t} that can be made?", gcd(x, y), slow, ok=lambda v: F(v).denominator == 1,
             wrong=[(small, "Divides both, but a larger number does too."), (g // small, "Divides both, but a larger number does too." if small > 1 else ""), (lcm(x, y), "The least common multiple."), (a + b, f"The number of things in each one, not the number of {t}."), (y - x if y > x else x - y, "Subtracts the two amounts."), (min(x, y), f"Uses up the {i if x < y else j}, but the rest does not divide evenly."), (g * 2, "Does not divide both numbers."), (g + 2, "Does not divide both numbers.")],
             step=f"You need the greatest number that divides both {x} and {y}.", trap="A common factor is not enough. It must be the greatest one.", full=f"{x} = {g} × {a} and {y} = {g} × {b}, and {a} and {b} share no factor. So {g} {t}, each with {a} {i} and {b} {j}.", how="Used the greatest common factor, then checked every smaller number.")


@act("math.geometry.coordinate", 2, "reflect, then slide")
def reflect_and_slide(r):
    x, y, d = r.choice([-7, -6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 7]), r.choice([-7, -6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 7]), r.randrange(2, 9)
    axis, way = r.choice("xy"), r.choice(["up", "down", "left", "right"])
    if abs(x) == abs(y):
        return None
    dx, dy = {"up": (0, d), "down": (0, -d), "left": (-d, 0), "right": (d, 0)}[way]
    P = lambda a, b: f"$({num(a)}, {num(b)})$"  # noqa: E731
    a, b = (x, -y) if axis == "x" else (-x, y)
    z = complex(x, y).conjugate() if axis == "x" else -complex(x, y).conjugate()
    z += complex(dx, dy)
    return Q(f"Point {P(x, y)} is reflected across the ${axis}$-axis and then moved {d} units {way}. What are the coordinates of the resulting point?", P(a + dx, b + dy), P(int(z.real), int(z.imag)),
             wrong=[(P(-a + dx, -b + dy), f"Reflects across the ${'y' if axis == 'x' else 'x'}$-axis instead."), (P(a - dx, b - dy), "Moves the wrong way."), (P(a, b), "Stops after the reflection."), (P(x + dx, y + dy), "Skips the reflection."), (P(-x + dx, -y + dy), "Changes both signs."), (P(a + dy, b + dx), "Moves along the wrong axis.")],
             step=f"Reflecting across the ${axis}$-axis changes the sign of ${'y' if axis == 'x' else 'x'}$: {P(a, b)}.", trap=f"The ${axis}$-coordinate stays the same when you reflect across the ${axis}$-axis.", full=f"After the reflection the point is {P(a, b)}. Moving {d} {way} gives {P(a + dx, b + dy)}.", how="Followed the two moves, then checked with complex numbers.")


@act("math.essential.proportions", 2, "scale on a map")
def map_scale(r):
    a, b, k = F(r.choice([1, 2, 3, 5]), r.choice([2, 4])), r.randrange(3, 30, 3), F(r.randrange(3, 24), 2)
    if a.denominator == 1:
        return None
    real = k * b / a
    if real.denominator != 1 or k == a:
        return None
    return Q(f"On a trail map, {m(a)} inch{'es' if a > 1 else ''} represents {b} miles. Two campsites are {dec(k)} inches apart on the map. What is the actual distance, in miles, between them?", real, only(F(n) for n in range(1, 3000) if n * a == k * b),
             wrong=[(k * b, f"Treats 1 inch as {b} miles."), (k * b * a, f"Multiplies by {m(a)} instead of dividing."), (F(b) / a, "The miles in 1 inch."), (k / a, f"The number of {m(a)}-inch steps, not the miles."), (k * b * 2, "Doubles without checking the scale."), (real / 2, "Halves the distance."), (real + b, "Counts one step too many.")],
             step=f"There are ${num(k)} \\div {num(a)} = {num(k / a)}$ steps of {m(a)} inch, and each is {b} miles.", trap=f"{b} miles goes with {m(a)} inch, not with 1 inch.", full=f"{m(k / a)} × {b} = {num(real)} miles.", how="Scaled the distance, then checked every whole number of miles.")


@act("math.essential.average_median", 2, "median and range together")
def fill_the_gap(r):
    xs = sorted(r.sample(range(10, 60), 6))
    gap = xs[3] - xs[2]
    if gap < 3:
        return None
    med = r.randrange(xs[2] + 1, xs[3])
    s = [*xs, med]
    r.shuffle(s)
    key = F(sum(s), 7)
    slow = only(v for v in range(0, 100) if sorted([*xs, v])[3] == med)
    if key.denominator != 1 or key == med:
        return None
    return Q(f"The median of the 7 numbers {', '.join(str(v) if v != med else '$n$' for v in s)} is {med}. What is the mean of the 7 numbers?", key, F(sum(xs) + slow, 7),
             wrong=[(F(med), "The median, not the mean."), (F(sum(xs), 6), "Leaves out the unknown number."), (F(xs[0] + xs[-1], 2), "Averages only the smallest and the largest."), (F(xs[-1] - xs[0]), "The range."), (F(sum(s), 6), "Divides by 6 instead of 7."), *near(key)],
             step=f"None of the known numbers is {med}, so $n$ must be the median itself: $n = {med}$.", trap="Put the numbers in order before you decide which one is in the middle.", full=f"In order: {', '.join(map(str, sorted(s)))}. They add to {sum(s)}, and {sum(s)} ÷ 7 = {num(key)}.", how="Placed the unknown in the middle, then checked every whole number for it.")
