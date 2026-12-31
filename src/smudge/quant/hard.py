"""Harder maths, two ideas to a question, and more quantity comparisons. One idea often serves several tests: each registers it under its own topic."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import combinations, permutations
from math import comb, factorial, isqrt

from smudge.quant.kit import Q, dec, lin, m, num, only, pct, plural, poly, pw, qc, relate, signed, template

sat, act, gre, gmat = (partial(template, e) for e in ("sat", "act", "gre", "gmat"))
SADV, SALG, SDATA, SGEO = "math.advanced_math", "math.algebra", "math.problem_solving_data", "math.geometry_trig"
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731


# ---- algebra and functions ----
@sat(f"{SADV}.nonlinear_equations", 4, "a line touches a parabola when the discriminant is 0")
@act("math.algebra.quadratics", 4, "a line touches a parabola when the discriminant is 0")
def touches_once(r):
    a, slope, h = r.choice([1, 2, 3]), r.randrange(-5, 6), r.randrange(1, 6)
    b, const = slope - 2 * a * h, r.randrange(a * h * h + 2, a * h * h + 20)
    key = F(const) - F((b - slope) ** 2, 4 * a)
    line = f"{poly([slope, 0])} + k" if slope else "k"
    return Q(f"In the $xy$-plane, the line $y = {line}$ and the parabola $y = {poly([a, b, const])}$ meet at exactly one point. What is the value of $k$?", key,
             only(k for k in range(-60, 60) if (b - slope) ** 2 == 4 * a * (const - k)), ok=WHOLE,
             wrong=[(F(const), f"The parabola's own constant."), (const - F(b * b, 4 * a), "The lowest point of the parabola, which leaves out the slope of the line."), (const + F((b - slope) ** 2, 4 * a), "A sign slip in the discriminant."),
                    (F(a * h * h), f"The amount to take from {const}."), (F(h), "The $x$-coordinate of the point where they meet."), (key + a, "Close, but no right step leads to it."), (key + h, "Adds the $x$-coordinate.")],
             step=f"Set them equal: ${poly([a, b - slope, const])} = k$ must have exactly one solution, so its discriminant is 0.", trap="One meeting point does not mean the vertex: the line is not flat." if slope else "Here the line is flat, so it touches at the vertex.",
             full=f"$({b - slope})^2 - 4({a})({const} - k) = 0$ gives ${const} - k = {num(F((b - slope) ** 2, 4 * a))}$, so $k = {num(key)}$.", how="Used the discriminant, then tried every whole number.")


@sat(f"{SADV}.nonlinear_equations", 4, "sum and product of roots")
@gmat("quant.algebra.quadratics", 4, "sum and product of roots")
@gre("quant.algebra.quadratics", 4, "sum and product of roots")
def one_root_a_multiple(r):
    n, t = r.choice([2, 3, 4, 5]), r.randrange(2, 8)
    s = (n + 1) * t
    word = {2: "twice", 3: "three times", 4: "four times", 5: "five times"}[n]
    return Q(f"In the equation $x^2 - {s}x + k = 0$, $k$ is a constant and one solution is {word} the other. What is the value of $k$?", F(n * t * t), only(p * (s - p) for p in range(1, s) if s - p == n * p), ok=WHOLE,
             wrong=[(F(s * s, 4), "Treats the two solutions as equal."), (F(n * s), "Multiplies the middle number by the ratio."), (F(t), "The smaller solution."), (F(n * t), "The larger solution."), (F(t * t), "Squares the smaller solution."),
                    (F(n * n * t * t), "Squares the larger solution."), (F(n * t * t + s), "Adds the sum of the solutions."), (F(n * t * t + n), "Close, but put it back into the question and it does not work.")],
             step=f"The solutions add up to {s} and multiply to $k$.", trap="$k$ is the product of the solutions, not one of them.", full=f"The solutions are $p$ and ${n}p$, so ${n + 1}p = {s}$ and $p = {t}$. The other is {n * t}, and $k = {t} \\times {n * t} = {n * t * t}$.",
             how="Used the sum and product of the roots, then tried every pair with that sum.")


@sat(f"{SADV}.nonlinear_equations", 4, "squaring can add a false solution")
@act("math.algebra.quadratics", 4, "squaring can add a false solution")
def root_that_fails(r):
    b, x = r.randrange(1, 7), 0
    x = b + r.randrange(2, 7)
    a, other = (x - b) ** 2 - x, 2 * b + 1 - x
    if a <= 0 or other == 0:
        return None
    return Q(f"What is the solution to the equation $\\sqrt{{x + {a}}} = x - {b}$?", F(x), only(k for k in range(-a, 200) if k >= b and k + a == (k - b) ** 2), ok=WHOLE,
             wrong=[(F(other), f"Solves the squared equation but makes the right side negative."), (F(x - b), "The value of each side, not of $x$."), (F(a + b), "Drops the square root."), (F(x + 1), "Close, but no right step leads to it."), (F(a - b if a > b else a + 2 * b), "Subtracts without squaring."),
                    (F(2 * b + 1), "The sum of the two solutions of the squared equation."), (F(x + b), "Adds where it should subtract.")],
             step=f"Square both sides, solve, then test each solution in the original.", trap=f"${other}$ solves the squared equation too, but it would make a square root negative.",
             full=f"Squaring gives ${poly([1, -(2 * b + 1), b * b - a])} = 0$, so $x = {x}$ or $x = {other}$. Only {x} works: $\\sqrt{{{x + a}}} = {x - b}$.", how="Solved the squared equation, then tested every whole number in the original.")


@sat(f"{SADV}.equivalent", 4, "a factor means a zero")
@act("math.algebra.quadratics", 4, "a factor means a zero")
def factor_fixes_a_constant(r):
    root, a, c0 = r.choice([-3, -2, 2, 3]), r.randrange(-6, 7), 0
    k = r.randrange(2, 12)
    c0 = -(root**3 + a * root**2 + k * root)
    if not a or not c0 or abs(c0) > 60:
        return None
    expr = f"x^3 {signed(a)}x^2 + kx {signed(c0)}".replace("+ 1x", "+ x").replace("- 1x", "- x")
    return Q(f"The polynomial ${expr}$ has ${lin(1, -root)}$ as a factor, and $k$ is a constant. What is the value of $k$?", F(k), F(-(root**3 + a * root**2 + c0), root), ok=WHOLE,
             wrong=[(F(-(-(root**3) + a * root**2 + c0), -root), f"Uses $x = {-root}$. The factor ${lin(1, -root)}$ is 0 at $x = {root}$."), (F(abs(root**3 + a * root**2 + c0)), f"Forgets to divide by {abs(root)}."), (F(abs(c0)), "The constant term."),
                    (F(k + abs(root)), "Close, but no right step leads to it."), (F(abs(a) + k), "Adds the other coefficient."), (F(abs(c0), abs(root)), "Leaves out the first two terms."), (F(k + 1), "Close, but no right step leads to it.")],
             step=f"The polynomial must equal 0 at $x = {root}$.", trap=f"${lin(1, -root)}$ is zero at {root}, not {-root}.", full=f"At $x = {root}$: ${num(root**3)} {signed(a * root**2)} + ({root})k {signed(c0)} = 0$, so $k = {k}$.", how="Set the polynomial to 0 at the zero of its factor, and rebuilt the constant the other way.")


@sat(f"{SADV}.nonlinear_functions", 3, "vertex form from a vertex and a point")
@act("math.functions.graphs", 3, "vertex form from a vertex and a point")
def parabola_from_vertex(r):
    a, h, k, d, e = r.choice([-3, -2, 2, 3]), r.randrange(1, 6), r.randrange(-6, 9), r.randrange(1, 4), r.randrange(4, 7)
    f = lambda x: a * (x - h) ** 2 + k  # noqa: E731
    key = F(f(h + e))
    B, C = -2 * a * h, a * h * h + k
    return Q(f"The graph of the quadratic function $f$ has its vertex at $({h}, {k})$ and passes through $({h + d}, {f(h + d)})$. What is the value of $f({h + e})$?", key, F(a * (h + e) ** 2 + B * (h + e) + C), ok=WHOLE,
             wrong=[(F(k + (f(h + d) - k) * e, d), "Treats the graph as a straight line."), (F(a * e + k), "Forgets to square."), (F(e * e + k), "Leaves out the stretch."), (F(-a * e * e + k), "Opens the graph the wrong way."), (F(a * e * e), "Leaves out the vertex's height."), (key + a, "Close, but no right step leads to it."), (key - a, "Close, but no right step leads to it.")],
             step=f"Write $f(x) = a(x - {h})^2 {signed(k)}$ and find $a$ from the point.", trap="Equal steps in $x$ do not give equal steps in $f(x)$.", full=f"${f(h + d)} = a({d})^2 {signed(k)}$ gives $a = {a}$. Then $f({h + e}) = {a}({e})^2 {signed(k)} = {num(key)}$.", how="Used vertex form, then the expanded form.")


@sat(f"{SALG}.systems", 4, "the same line written twice")
@act("math.algebra.systems", 4, "the same line written twice")
def endless_solutions(r):
    a, b, c0, n = r.randrange(2, 8), r.randrange(2, 8), r.randrange(3, 13), r.choice([2, 3, 4, 5])
    if a == b:
        return None
    key = F(n * b + n * c0)
    return Q(f"${a}x + {b}y = {c0}$\n\n${n * a}x + py = q$\n\nIn the system above, $p$ and $q$ are constants, and the system has infinitely many solutions. What is the value of $p + q$?", key,
             only(p + q for p in range(1, 60) for q in range(1, 80) if n * a * b == a * p and n * a * c0 == a * q), ok=WHOLE,
             wrong=[(F(b + c0), "Adds the numbers in the first equation."), (F(n * b), "Finds $p$ only."), (F(n * c0), "Finds $q$ only."), (F(b + c0 + 2 * (n * a - a)), "Adds the same amount to each number in place of multiplying."), (F(n * b + c0), "Scales $p$ but not $q$."), (F(n * (a + b + c0)), "Counts the $x$ coefficient too.")],
             step=f"The second equation must be the first one times {n}.", trap="Every number is multiplied, the right side too.", full=f"${n * a} = {n} \\times {a}$, so $p = {n} \\times {b} = {n * b}$ and $q = {n} \\times {c0} = {n * c0}$. The sum is {num(key)}.", how="Scaled the first equation, then searched for the pairs that match.")


@sat(f"{SADV}.nonlinear_equations", 3, "an absolute value has two solutions")
@act("math.algebra.linear", 3, "an absolute value has two solutions")
def absolute_value_gap(r):
    a, x, gap = r.choice([2, 3, 4, 5]), r.randrange(2, 9), r.randrange(2, 9)
    b, c0 = a * x, a * gap
    return Q(f"What is the positive difference between the two solutions of $|{a}x - {b}| = {c0}$?", F(2 * gap), (lambda s: max(s) - min(s))([F(k, a) for k in range(-300, 300) if abs(k - b) == c0]), ok=WHOLE,
             wrong=[(F(gap), "Half the gap: the distance from the middle to one solution."), (F(2 * c0), f"Forgets to divide by {a}."), (F(c0), "The right side of the equation."), (F(x + gap), "The larger solution."), (F(2 * x), "The sum of the solutions."), (F(b + c0), f"Stops at ${a}x = {b + c0}$.")],
             step=f"Solve ${a}x - {b} = {c0}$ and ${a}x - {b} = -{c0}$.", trap="It asks for the distance between the solutions, not for one of them.", full=f"The solutions are {x + gap} and ${x - gap}$, which are {2 * gap} apart.", how="Solved both cases, then listed every solution.")


@sat(f"{SADV}.nonlinear_equations", 3, "write both sides with the same base")
@act("math.functions.exponential_log", 3, "write both sides with the same base")
def exponents_must_match(r):
    b, p, q0 = r.choice([2, 3, 5]), r.choice([2, 3]), r.choice([3, 4])
    s, x = r.randrange(1, 7), r.randrange(2, 12)
    t = (p * (x + s) - q0 * x)
    if p >= q0 or b == 5 and q0 == 4 or t == 0:
        return None
    return Q(f"If ${b**p}^{{x + {s}}} = {b}^{{{q0}x {signed(t)}}}$, what is the value of $x$?", F(x), only(k for k in range(-40, 60) if p * (k + s) == q0 * k + t), ok=WHOLE,
             wrong=[(F(abs(s - t), q0 - 1), f"Compares the exponents without rewriting {b**p}."), (F(abs(p + s - t), q0 - 1), f"Adds {p} to the exponent in place of multiplying."), (F(x + s), "The first exponent, not $x$."), (F(p * (x + s)), "The value of each exponent."), (F(x + 1), "Close, but no right step leads to it."),
                    (F(abs(s - t) + 1), "Leaves out the brackets."), (F(2 * x), "Close, but no right step leads to it."), (F(x - 1), "Close, but no right step leads to it.")],
             step=f"${b**p} = {b}^{p}$, so the left side is ${b}^{{{p}(x + {s})}}$.", trap=f"The {p} multiplies the whole exponent, $x + {s}$.", full=f"${p}x + {p * s} = {q0}x {signed(t)}$, so $x = {x}$.", how="Matched the exponents, then tried whole numbers.")


# ---- geometry ----
@sat(f"{SGEO}.circles", 4, "a tangent is at right angles to the radius")
@act("math.geometry.circles", 4, "a tangent is at right angles to the radius")
def tangent_slope(r):
    h, k = r.randrange(-5, 6), r.randrange(-5, 6)
    dx, dy = r.choice([(3, 4), (4, 3), (5, 12), (12, 5), (8, 6), (6, 8), (1, 2), (2, 1), (2, 3), (3, 2)])
    key = F(-dx, dy)
    t = lambda v: f"(x {signed(-v)})^2" if v else "x^2"  # noqa: E731
    return Q(f"A circle in the $xy$-plane has the equation ${t(h)} + {t(k).replace('x', 'y')} = {dx * dx + dy * dy}$. The point $({h + dx}, {k + dy})$ is on the circle. What is the slope of the line that touches the circle at that point?", key,
             only(s for s in {F(p, q) for p in range(-15, 16) for q in range(1, 16)} if s * F(dy, dx) == -1), show=m, shuffle=True,
             wrong=[(F(dy, dx), "The slope of the radius."), (-key, "A sign slip."), (F(-dy, dx), "Changes the sign of the radius's slope but does not flip it."), (F(k + dy, h + dx) if h + dx else None, "The slope from the origin, which is not the center.")],
             step=f"The radius runs from $({h}, {k})$ to $({h + dx}, {k + dy})$, so its slope is ${num(F(dy, dx))}$.", trap="The tangent's slope is the negative reciprocal: flip it and change the sign.", full=f"The radius has slope ${num(F(dy, dx))}$. The tangent is at right angles to it, so its slope is ${num(key)}$.", how="Flipped the radius's slope, then searched for the slope that makes a right angle.")


@sat(f"{SGEO}.right_triangles_trig", 4, "sine of an angle is cosine of what completes it to 90")
@act("math.geometry.trig", 4, "sine of an angle is cosine of what completes it to 90")
def sine_is_cosine(r):
    a, c0, x = r.randrange(2, 6), r.randrange(1, 5), r.randrange(5, 13)
    b = r.randrange(2, 20)
    d = 90 - b - (a + c0) * x
    if not 0 < d < 40 or a == c0 or b == d:
        return None
    return Q(f"In a right triangle, one acute angle measures $({a}x + {b})°$ and $\\sin({a}x + {b})° = \\cos({lin(c0, d)})°$, where both angles are between 0° and 90°. What is the value of $x$?", F(x), only(k for k in range(1, 90) if a * k + b + c0 * k + d == 90), ok=WHOLE,
             wrong=[(F(abs(d - b), abs(a - c0)), "Sets the two angles equal."), (F(180 - b - d, a + c0), "Makes them add up to 180."), (F(a * x + b), "The first angle, not $x$."), (F(c0 * x + d), "The second angle, not $x$."), (F(90, a + c0), "Leaves out the constants."), (F(x + 2), "Close, but no right step leads to it."), (F(x + 5), "Close, but no right step leads to it."), (F(x - 3), "Close, but no right step leads to it.")],
             step="The two angles add up to 90°.", trap="Sine and cosine are equal when the angles add up to 90, not when they are the same.", full=f"$({a}x + {b}) + ({lin(c0, d)}) = 90$, so ${a + c0}x = {90 - b - d}$ and $x = {x}$.", how="Added the angles to 90, then tried every whole number.")


@sat(f"{SGEO}.area_volume", 3, "area grows with the square of the scale")
@act("math.geometry.area_volume", 3, "area grows with the square of the scale")
@gre("quant.geometry.similar", 3, "area grows with the square of the scale")
def similar_areas(r):
    p, q0 = r.choice([(2, 3), (2, 5), (3, 4), (3, 5), (4, 5), (1, 3), (5, 6)])
    u, per = r.randrange(2, 9), r.randrange(4, 9) * 3      # long enough to hold the area: a square of this perimeter holds more
    small, big = p * p * u, q0 * q0 * u
    return Q(f"Two similar polygons have perimeters of {p * per} centimeters and {q0 * per} centimeters. The area of the smaller one is {small} square centimeters. What is the area of the larger one, in square centimeters?", F(big), only(x for x in range(1, 3000) if x * (p * per) ** 2 == small * (q0 * per) ** 2), ok=WHOLE,
             wrong=[(F(small * q0, p), "Scales the area by the ratio of the perimeters. Area uses its square."), (F(small + (q0 - p) * per), "Adds the difference of the perimeters."), (F(small * q0**3, p**3), "Uses the cube of the ratio."), (F(small + q0 * q0 - p * p), "Adds the difference of the squares."),
                    (F(2 * small * q0, p), "Doubles in place of squaring."), (F(small * q0 * q0), f"Forgets to divide by {p * p}."), (F(big + p), "Close, but no right step leads to it.")],
             step=f"The sides are in the ratio {p} to {q0}, so the areas are in the ratio {p * p} to {q0 * q0}.", trap="Double the sides and the area is four times as big.", full=f"${small} \\times \\frac{{{q0 * q0}}}{{{p * p}}} = {big}$.", how="Squared the scale, then searched for the area in proportion.")


@sat(f"{SGEO}.area_volume", 4, "percent changes to a radius count twice")
@act("math.geometry.area_volume", 4, "percent changes to a radius count twice")
@gmat("quant.word_rates.percents", 4, "percent changes to a radius count twice")
def can_redesigned(r):
    up, down = r.choice([10, 20, 30, 40, 50]), r.choice([10, 20, 25, 30, 40, 50])
    new = F((100 + up) ** 2 * (100 - down), 10000)
    key = new - 100
    if key <= 4:
        return None
    vol = lambda rad, h: rad * rad * h  # noqa: E731
    return Q(f"The volume of a can is proportional to its height times the square of its radius. A company redesigns the can. The radius goes up by {up}% and the height goes down by {down}%. By what percent does the volume go up?", key, F(vol(100 + up, 100 - down), vol(100, 100)) * 100 - 100, show=pct,
             wrong=[(F(2 * up - down), "Adds the percent changes."), (F((100 + up) * (100 - down), 100) - 100, "Counts the radius once. The volume uses its square."), (F(up + down), "Adds the two numbers."), (new, "The new volume as a percent of the old one, not the change."), (F((100 + up) ** 2, 100) - 100, "Leaves out the height."), (F(up), "The change in the radius."), (key + 5, "Close, but no right step leads to it."), (F(up - down), "Subtracts the two percents.")],
             step=f"The volume is multiplied by ${dec(F(100 + up, 100))}^2 \\times {dec(F(100 - down, 100))}$.", trap="The radius is squared, so its change counts twice.", full=f"${dec(F(100 + up, 100))}^2 \\times {dec(F(100 - down, 100))} = {dec(new / 100)}$, which is {pct(key)} more.", how="Multiplied the factors, then worked out both volumes from a can 100 by 100.")


@sat(f"{SGEO}.circles", 3, "a sector is a share of the circle")
@act("math.geometry.circles", 3, "a sector is a share of the circle")
@gre("quant.geometry.circles", 3, "a sector is a share of the circle")
def sector_from_arc(r):
    rad, deg = r.choice([4, 6, 8, 9, 10, 12]), r.choice([30, 40, 45, 60, 72, 90, 120, 135, 150])
    arc, area = F(2 * rad * deg, 360), F(rad * rad * deg, 360)
    if arc.denominator != 1 or area.denominator != 1:
        return None
    s = lambda v: f"${num(v)}\\pi$" if v != 1 else "$\\pi$"  # noqa: E731
    return Q(f"In a circle with a radius of {rad}, an arc has a length of {s(arc)}. What is the area of the sector with that arc?", area, arc * rad / 2, show=s, ok=WHOLE,
             wrong=[(arc * rad, "Leaves out the half."), (F(rad * rad), "The area of the whole circle."), (arc / 2, "Leaves out the radius."), (2 * area, "Doubles the area."), (arc + rad, "Adds the radius."), (F(rad * rad) - area, "The rest of the circle."), (arc * arc / 2 if arc % 2 == 0 else None, "Uses the arc in place of the radius."), (area + arc, "Adds the arc.")],
             step=f"The arc is ${num(F(deg, 360))}$ of the full circumference, ${2 * rad}\\pi$.", trap="The share is the same for the area, but it is a share of $\\pi r^2$.", full=f"${num(F(deg, 360))} \\times {rad * rad}\\pi$ is {s(area)}.", how="Took the share of the circle, then used half the arc times the radius.")


# ---- data and number ----
@sat(f"{SDATA}.one_variable_data", 3, "a combined mean is weighted")
@act("math.statistics.center_spread", 3, "a combined mean is weighted")
@gmat("quant.counting_prob.statistics", 3, "a combined mean is weighted")
def other_groups_mean(r):
    n1, n2, m1, m2 = r.choice([8, 10, 12, 15, 20]), r.choice([10, 16, 24, 25, 30]), r.randrange(60, 80), r.randrange(80, 96)
    whole = F(n1 * m1 + n2 * m2, n1 + n2)
    if whole.denominator != 1 or n1 == n2:
        return None
    return Q(f"The mean score of all {n1 + n2} students who took a test was {num(whole)}. The mean score of the {n1} students in the morning group was {m1}. What was the mean score of the other {n2} students?", F(m2), F((n1 + n2) * whole - n1 * m1, n2), ok=WHOLE,
             wrong=[(2 * whole - m1, "Treats the groups as the same size."), (F(m1 + whole, 2), "Averages the two means given."), (whole, "The mean of everyone."), (whole + 1, "Close, but put it back into the question and it does not work."), (F(m2 + 2), "Close, but put it back into the question and it does not work."), (F(m2 + 5), "Close, but put it back into the question and it does not work."), (F(m2 - 3), "Close, but put it back into the question and it does not work."), (F(m2 + 8), "Close, but put it back into the question and it does not work."), (F(m2 - 1), "Close, but put it back into the question and it does not work.")],
             step=f"Turn means into totals: ${n1 + n2} \\times {num(whole)}$ and ${n1} \\times {m1}$.", trap="The groups are not the same size, so the middle of the two means is not the overall mean.", full=f"${num((n1 + n2) * whole)} - {n1 * m1} = {n2 * m2}$, and ${n2 * m2} \\div {n2} = {m2}$.", how="Subtracted totals, starting from both groups' own scores.")


@sat(f"{SDATA}.percentages", 3, "percent of a percent")
@act("math.essential.rates_percents", 3, "percent of a percent")
@gre("quant.arithmetic.percents", 3, "percent of a percent")
def percent_chain(r):
    up, down = r.choice([10, 20, 25, 40, 50, 60]), r.choice([10, 20, 25, 30, 40, 50])
    key = F((100 + up) * (100 - down), 100)
    if key == 100 or key.denominator > 2:
        return None
    return Q(f"The number $x$ is {up}% greater than $y$, and $y$ is {down}% less than $z$, where $z$ is positive. The number $x$ is what percent of $z$?", key, F(200 * F(100 - down, 100) * F(100 + up, 100), 200) * 100, show=pct,
             wrong=[(F(100 + up - down), "Adds and subtracts percents of different numbers."), (F((100 - up) * (100 + down), 100), "Turns the rise into a fall and the fall into a rise."), (F((100 + up) * (100 + down), 100), "Takes both as a rise."), (F(up * down, 100), "Multiplies the two percents."), (F(100 - down), "$y$ as a percent of $z$."), (F(100 + up), "$x$ as a percent of $y$."), (abs(key - 100), "The change, not the percent of $z$.")],
             step=f"Let $z = 100$. Then $y = {100 - down}$.", trap=f"The {up}% is of $y$, which is smaller than $z$.", full=f"$x = {dec(F(100 + up, 100))} \\times {100 - down} = {dec(key)}$ when $z = 100$, so $x$ is {pct(key)} of $z$.", how="Used z = 100, then z = 200.")


@sat(f"{SDATA}.ratios_rates", 2, "square units convert twice")
@act("math.essential.proportions", 2, "square units convert twice")
def square_units(r):
    small, big, n, thing = r.choice([("feet", "yards", 3, "carpet"), ("centimeters", "decimeters", 10, "fabric"), ("inches", "feet", 12, "tile")])
    k = r.randrange(3, 16)
    return Q(f"A roll of {thing} covers {k} square {big}. How many square {small} does it cover? (There are {n} {small} in 1 {big[:-1] if big != 'feet' else 'foot'}.)", F(k * n * n), F((k * n) * n),
             wrong=[(F(k * n), "Converts once. A square unit has two sides to convert."), (F(k * n * 2), "Doubles in place of squaring."), (F(n * n), "One square unit, not all of them."), (F(k * n * n * n), "Converts three times."), (F(k * n * n + n), "Close, but no right step leads to it."), (F(k * k * n), "Squares the wrong number.")],
             step=f"One square {big[:-1] if big != 'feet' else 'foot'} is ${n} \\times {n} = {n * n}$ square {small}.", trap="Both sides of the square convert, so the number is squared.", full=f"${k} \\times {n * n} = {k * n * n}$.", how="Squared the conversion, then converted a strip one side at a time.")


@sat(f"{SDATA}.two_variable_data", 2, "a residual is real minus predicted")
@act("math.statistics.two_variable", 2, "a residual is real minus predicted")
def above_the_line(r):
    a, b, x, off = r.choice([F(3, 2), F(5, 2), F(2), F(3), F(9, 2)]), r.randrange(8, 40), r.choice([6, 8, 10, 12, 14]), r.randrange(2, 9)
    real = a * x + b + off
    return Q(f"A line of best fit for a set of data is $y = {dec(a)}x + {b}$, where $x$ is hours of practice and $y$ is a score. One student practiced {x} hours and scored {num(real)}. How many points higher is that than the line predicts?", F(off), real - only(y for y in range(0, 400) if y == a * x + b), ok=WHOLE,
             wrong=[(real - a * x, f"Leaves out the {b}."), (a * x + b, "The predicted score."), (real - b, "Leaves out the hours."), (F(b), "The score at zero hours."), (F(off + 1), "Close, but no right step leads to it."), (F(off + 3), "Close, but no right step leads to it."), (F(off - 1), "Close, but no right step leads to it.")],
             step=f"Put $x = {x}$ in the line first.", trap="The question is about the gap between the point and the line, not the score itself.", full=f"The line gives ${dec(a)}({x}) + {b} = {num(a * x + b)}$. ${num(real)} - {num(a * x + b)} = {off}$.", how="Subtracted the predicted score, found a second time by search.")


@act("math.statistics.probability", 3, "at least: count what is left out")
@gmat("quant.counting_prob.counting", 4, "at least: add the cases")
@gre("quant.data_analysis.counting", 4, "at least: add the cases")
def at_least_two(r):
    a, b, k = r.randrange(3, 7), r.randrange(3, 7), r.choice([3, 4])
    key = sum(comb(a, i) * comb(b, k - i) for i in range(2, k + 1))
    listed = sum(sum(p < a for p in t) >= 2 for t in combinations(range(a + b), k))
    return Q(f"A committee of {k} people is chosen from {a} teachers and {b} parents. How many different committees have at least 2 teachers?", F(key), F(listed), ok=WHOLE,
             wrong=[(F(comb(a, 2) * comb(b, k - 2)), "Counts exactly 2 teachers and leaves out more."), (F(comb(a, 2) * comb(a + b - 2, k - 2)), "Picks 2 teachers, then anyone. That counts some committees more than once."), (F(comb(a + b, k)), "Counts every committee."), (F(comb(a + b, k) - comb(b, k)), "Counts at least 1 teacher."),
                    (F(comb(a + b, k) - key), "Counts the committees that do not fit."), (F(key + a), "Close, but no right step leads to it."), (F(max(1, key - b)), "Close, but no right step leads to it.")],
             step=f"Add the cases: exactly 2 teachers, exactly 3{', exactly 4' if k == 4 else ''}.", trap="Picking 2 teachers and then anyone counts the same committee more than once.", full="$" + " + ".join(f"{comb(a, i)} \\times {comb(b, k - i)}" for i in range(2, k + 1)) + f" = {key}$.", how="Added the cases, then listed every committee.")


@act("math.statistics.probability", 2, "at least one is 1 minus none")
@gre("quant.data_analysis.probability", 3, "at least one is 1 minus none")
def at_least_one(r):
    p, q0 = r.sample([F(1, 2), F(1, 3), F(1, 4), F(2, 3), F(3, 4), F(1, 5), F(2, 5), F(3, 5)], 2)
    key = 1 - (1 - p) * (1 - q0)
    return Q(f"The probability that it rains on Saturday is {m(p)}. The probability that it rains on Sunday is {m(q0)}, whatever happens on Saturday. What is the probability that it rains on at least one of the two days?", key, p * q0 + p * (1 - q0) + (1 - p) * q0,
             wrong=[(p + q0 if p + q0 < 1 else None, "Adds the two, which counts rain on both days twice."), (p * q0, "Rain on both days."), ((1 - p) * (1 - q0), "No rain at all."), (p * (1 - q0) + (1 - p) * q0, "Rain on exactly one day."), (1 - p * q0, "At least one dry day."), (max(p, q0), "The larger one alone.")], shuffle=True, show=m,
             step=f"Find the chance of no rain: ${num(1 - p)} \\times {num(1 - q0)}$.", trap="Adding the two chances counts a weekend with rain on both days twice.", full=f"$1 - {num((1 - p) * (1 - q0))} = {num(key)}$.", how="Took away the chance of none, then added the three ways it can rain.")


@act("math.statistics.probability", 3, "the second draw depends on the first")
@gmat("quant.counting_prob.probability", 3, "the second draw depends on the first")
def same_color(r):
    a, b = r.randrange(3, 9), r.randrange(3, 9)
    n = a + b
    key = F(a * (a - 1) + b * (b - 1), n * (n - 1))
    thing, c1, c2 = r.choice([("marbles", "red", "blue"), ("socks", "black", "gray"), ("tickets", "green", "yellow"), ("tiles", "white", "brown")])
    bag = [0] * a + [1] * b
    pairs = [x == y for x, y in combinations(bag, 2)]
    return Q(f"A bag holds {a} {c1} {thing} and {b} {c2} {thing}. Two {thing} are taken out at random, one after the other, and the first is not put back. What is the probability that both are the same color?", key, F(sum(pairs), len(pairs)), show=m, shuffle=True,
             wrong=[(F(a * a + b * b, n * n), "Puts the first one back."), (F(a * (a - 1), n * (n - 1)), f"Both {c1} only."), (F(b * (b - 1), n * (n - 1)) if a != b else None, f"Both {c2} only."), (1 - key, "Two different colors."), (F(a * (a - 1) * b * (b - 1), (n * (n - 1)) ** 2), "Multiplies the two cases in place of adding them."), (F(1, 2), "Treats same and different as equally likely.")],
             step=f"Add two cases: both {c1}, or both {c2}.", trap="After the first draw there is one fewer in the bag, and one fewer of that color.", full=f"${num(F(a, n))} \\times {num(F(a - 1, n - 1))} + {num(F(b, n))} \\times {num(F(b - 1, n - 1))} = {num(key)}$.", how="Added the two cases, then listed every pair.")


@sat(f"{SDATA}.ratios_rates", 3, "a ratio changes when one part grows")
@act("math.essential.proportions", 3, "a ratio changes when one part grows")
@gre("quant.arithmetic.ratios", 3, "a ratio changes when one part grows")
def ratio_after_adding(r):
    p, q0 = r.choice([(2, 3), (3, 4), (2, 5), (3, 5), (4, 5), (3, 7), (5, 8)])
    u, add = r.randrange(3, 13), r.randrange(2, 25)
    new = F(p * u + add, q0 * u)
    if new.denominator > 9 or new.numerator > 12 or new == 1 or new.denominator == 1 or new.denominator == q0:
        return None
    x, y, where = r.choice([("cats", "dogs", "shelter"), ("novels", "biographies", "small library"), ("vans", "trucks", "parking lot")])
    return Q(f"The ratio of {x} to {y} at a {where} is {p} to {q0}. After {add} more {x} arrive and nothing else changes, the ratio is {new.numerator} to {new.denominator}. How many {y} are there?", F(q0 * u), only(d for d in range(q0, 400, q0) if F(d * p, q0) + add == new * d), ok=WHOLE,
             wrong=[(F(p * u), f"The {x} at the start."), (F(p * u + add), f"The {x} at the end."), (F(u), "One part of the ratio."), (F(q0 * u + p * u), f"All the {x} and {y} at the start."), (F(add * q0), "Multiplies the number that arrived by the ratio."), (F(q0 * u + q0), "One part too many."), (F(q0 * u - q0), "One part too few."), (F(q0 * u + 2 * q0), "Two parts too many.")],
             step=f"Call them ${p}n$ and ${q0}n$. Then $\\frac{{{p}n + {add}}}{{{q0}n}} = {num(new)}$.", trap=f"The {y} do not change, so write both ratios over the same number of {y}.", full=f"${new.denominator}({p}n + {add}) = {new.numerator}({q0}n)$ gives $n = {u}$, so there are ${q0} \\times {u} = {q0 * u}$ {y}.", how="Solved for one part, then tried every possible number.")


@act("math.statistics.counting", 4, "count the rows to leave out")
def kept_apart(r):
    n, (one, two_) = r.choice([4, 5, 6]), r.sample(["Ana", "Ben", "Chloe", "Dev", "Emi", "Farid", "Gus", "Hana"], 2)
    what, spot = r.choice([("students sit in a row of {n} chairs", "sit next to each other"), ("runners line up for a photo in one row", "stand next to each other"), ("songs, each by a different singer, are put in a playlist", "have songs right after one another")])
    key = factorial(n) - 2 * factorial(n - 1)
    listed = sum(abs(x.index(0) - x.index(1)) > 1 for x in permutations(range(n)))
    return Q(f"{n} {what.format(n=n)}. {one} and {two_}, two of the {n}, may not {spot}. How many different orders are possible?".replace("singer, are", "singer, are"), F(key), F(listed), ok=WHOLE,
             wrong=[(F(factorial(n)), "Leaves out the rule."), (F(2 * factorial(n - 1)), "The orders that break the rule."), (F(factorial(n) - factorial(n - 1)), "Forgets that the two can be side by side in 2 orders."), (F(factorial(n - 1)), "Counts the two as one."), (F(factorial(n - 2)), "Places only the others."), (F(key + factorial(n - 2)), "Close, but no right step leads to it."), (F(key // 2), "Counts each order once for the two of them.")],
             step=f"Count every order, then take away those with {one} and {two_} together.", trap="Two people together can stand in 2 orders, so count the pairs twice.", full=f"${n}! = {factorial(n)}$. Together they act as one, in 2 orders: $2 \\times {n - 1}! = {2 * factorial(n - 1)}$. That leaves {key}.", how="Took away the orders that break the rule, then listed every order.")


@act("math.essential.number_forms", 3, "prime factors in a factorial")
@gmat("quant.arithmetic_number.divisibility", 4, "prime factors in a factorial")
def power_in_factorial(r):
    p, n = r.choice([2, 3, 5]), r.randrange(12, 41)
    key, k = 0, p
    while k <= n:
        key, k = key + n // k, k * p
    f, count = factorial(n), 0
    while f % p == 0:
        f, count = f // p, count + 1
    if n < p * p or key == n // p:
        return None
    return Q(f"If ${n}!$ is the product of the whole numbers from 1 to {n}, what is the greatest whole number $k$ for which ${p}^k$ is a factor of ${n}!$?", F(key), F(count), ok=WHOLE,
             wrong=[(F(n // p), f"Counts each multiple of {p} once. Multiples of {p * p} give two."), (F(n // p + 1), "Close, but no right step leads to it."), (F(n // (p * p)), f"Counts only multiples of {p * p}."), (F(key + 1), "One too many."), (F(key + 2), "Two too many."), (F(max(1, key - 1)), "One too few."), (F(n - n // p), f"Counts the numbers that are not multiples of {p}."), (F(key + 4), "Close, but no right step leads to it.")],
             step=f"Count the multiples of {p} up to {n}, then those of {p * p}, and so on.", trap=f"{p * p} holds two {p}s, so it counts twice.", full=f"${' + '.join(str(n // p**i) for i in range(1, 7) if p**i <= n)} = {key}$.", how="Added the multiples, then divided the factorial itself.")


@gmat("quant.word_rates.mixtures", 4, "what stays after two swaps")
@gre("quant.word_problems.mixtures", 4, "what stays after two swaps")
def twice_replaced(r):
    v, d = r.choice([(20, 4), (20, 5), (40, 8), (40, 10), (50, 10), (50, 5), (60, 12), (30, 6), (30, 3), (80, 20)])
    key = F((v - d) ** 2, v)
    if key.denominator > 2:
        return None
    left = F(v)
    for _ in range(2):
        left -= left * F(d, v)
    return Q(f"A tank holds {v} liters of pure juice. A worker takes out {d} liters and puts in {d} liters of water, then mixes it. The worker then does the same thing once more. How many liters of juice are left in the tank?", key, left, show=dec, ok=lambda x: F(x).denominator <= 2,
             wrong=[(F(v - 2 * d), f"Takes out {d} liters of juice both times. The second time it is part water."), (F(v - d), "Stops after the first swap."), (F(v) - key, "The water, not the juice."), (F(2 * d), "All the liquid taken out."), (key + d, "Close, but no right step leads to it."), (key + 1, "Close, but no right step leads to it."), (key - 1, "Close, but no right step leads to it.")],
             step=f"Each time, ${num(F(v - d, v))}$ of the juice stays.", trap="The second time, what comes out is part water.", full=f"${v} \\times {num(F(v - d, v))} \\times {num(F(v - d, v))} = {dec(key)}$.", how="Multiplied the shares, then followed the tank step by step.")


@gmat("quant.word_rates.work", 4, "one is slower by a set time")
@gre("quant.word_problems.work", 4, "one is slower by a set time")
def slower_by_hours(r):
    b, a = r.choice([(4, 12), (6, 12), (3, 6), (10, 15), (12, 24), (12, 36), (20, 30), (8, 24), (6, 30), (15, 30), (5, 20), (10, 40), (14, 35), (18, 36)])
    t, d = F(a * b, a + b), a - b
    if t.denominator != 1:
        return None
    co = d - 2 * t
    mid = f"{'+' if co > 0 else '-'} {'' if abs(co) == 1 else num(abs(co))}x " if co else ""
    return Q(f"Working together at their own steady rates, two printers finish a job in {num(t)} hours. Working alone, the slower one takes {d} hours longer than the faster one. How many hours does the faster printer take alone?", F(b), only(x for x in range(1, 100) if F(1, x) + F(1, x + d) == 1 / t), ok=WHOLE,
             wrong=[(F(a), "The slower printer."), (2 * t, "Treats them as the same speed."), (t + d, "Adds the difference to the time together."), (F(d), "The difference."), (t, "The time together."), (F(b + 1), "Close, but put it back into the question and it does not work."), (F(b + 3), "Close, but put it back into the question and it does not work."), (F(max(1, b - 1)), "Close, but put it back into the question and it does not work.")],
             step=f"With $x$ for the faster one: $\\frac{{1}}{{x}} + \\frac{{1}}{{x + {d}}} = \\frac{{1}}{{{num(t)}}}$.", trap="Alone, each printer takes longer than the two take together.", full=f"Quickest is to test the choices: ${b}$ gives $\\frac{{1}}{{{b}}} + \\frac{{1}}{{{a}}} = \\frac{{1}}{{{num(t)}}}$. Algebra agrees. Clear the fractions: $x^2 {mid}- {num(t * d)} = 0$, or $(x - {b})(x + {num(F(t * d, b))}) = 0$. A time cannot be negative, so $x = {b}$.", how="Built from both times, then tried every whole number of hours.")


@act("math.statistics.counting", 3, "three groups that overlap")
@gmat("quant.counting_prob.sets", 4, "three groups that overlap")
@gre("quant.data_analysis.sets", 4, "three groups that overlap")
def three_clubs(r):
    parts = [r.randrange(3, 13) for _ in range(3)] + [r.randrange(2, 7) for _ in range(3)]
    all3, none = r.randrange(2, 8), r.randrange(0, 9)
    a, b, c0 = parts[0] + parts[3] + parts[4] + all3, parts[1] + parts[3] + parts[5] + all3, parts[2] + parts[4] + parts[5] + all3
    two_, n = sum(parts[3:]), sum(parts) + all3 + none
    key = F(a + b + c0 - two_ + none - n, 2)
    tail = f" {plural(none, 'student is', 'students are')} in none of them." if none else " Every student is in at least one."
    return Q(f"In a class of {n} students, {a} are in the chess club, {b} are in the drama club and {c0} are in the garden club. Exactly {two_} students are in exactly two of the clubs.{tail} How many students are in all three?", key, F(all3), ok=WHOLE,
             wrong=[(F(a + b + c0 - two_ + none - n), "Takes off the students in all three once. They were counted three times."), (F(two_), "The students in exactly two."), (F(a + b + c0 - n), "Everyone counted more than once."), (key + 1, "Close, but put it back into the question and it does not work."), (key + 3, "Close, but put it back into the question and it does not work."), (key + 2, "Close, but put it back into the question and it does not work."), (key - 1, "Close, but put it back into the question and it does not work."), (key + none, "Adds the students in no club.")],
             step=f"Add the clubs: ${a} + {b} + {c0} = {a + b + c0}$. Students in two clubs are counted twice, students in three are counted three times.", trap="A student in all three clubs is two extra counts, not one.", full=f"${a + b + c0} - {two_} - 2t = {n - none}$, so $t = {num(key)}$.", how="Solved the count, starting from a class built part by part.")


# ---- GRE quantity comparisons ----
def _qc(given, a, b, pairs, step, trap, full):
    k = relate(pairs)
    some = "True in some cases the question allows, not in all."
    why = {"A": some if k == "D" else f"Quantity A is not larger here. {trap}", "B": some if k == "D" else f"Quantity B is not larger here. {trap}",
           "C": "They are equal in one case at most." if k == "D" else f"One is larger. {trap}", "D": "What is given settles it: every allowed case comes out the same way."}
    return Q(qc(given, a, b), k, k, kind="qc", wrong=[(x, w) for x, w in why.items() if x != k], step=step, trap=trap, full=full, how="Worked out both quantities exactly for every case the question allows.")


@gre("quant.geometry.polygons", 3, "for one perimeter, a square holds the most")
def qc_same_perimeter(r):
    s, d = r.randrange(5, 15), r.randrange(1, 5)
    return _qc(f"A square and a rectangle that is not a square both have a perimeter of {4 * s}. The rectangle's width is {s - d}.", "The area of the square", ("The area of the rectangle" + (f", plus {k}" if (k := r.choice([0, d, d * d, d * d + 2])) else "")) if d > 1 else "The area of the rectangle", [(s * s, (s - d) * (s + d) + (k if d > 1 else 0))],
               f"The square's side is {s}. The rectangle is {s - d} by {s + d}.", "Equal perimeters do not mean equal areas.", f"The areas are {s * s} and ${s - d} \\times {s + d} = {(s - d) * (s + d)}$, so the square is larger by {d * d}.")


@gre("quant.arithmetic.percents", 3, "two percents of different numbers")
def qc_up_then_down(r):
    (up, down), price = r.choice([(10, 10), (20, 20), (25, 25), (25, 20), (25, 20), (50, 30), (60, 40), (100, 50), (40, 25), (20, 15), (30, 25)]), r.choice([80, 120, 200, 400])
    end = F(price * (100 + up) * (100 - down), 10000)
    return _qc(f"A price of \\${price} is raised by {up}%, and the new price is then cut by {down}%.", "The final price", f"\\${price}", [(end, price)], f"Multiply by ${dec(F(100 + up, 100))} \\times {dec(F(100 - down, 100))}$.",
               "The cut is a percent of the higher price, so it takes off more than it seems.", f"The final price is \\${dec(end)}. Compare it with \\${price}.")


@gre("quant.word_problems.rates", 3, "average speed leans to the slower part")
def qc_average_speed(r):
    a, b = r.sample([20, 30, 40, 45, 50, 60, 75, 80], 2)
    by_time = r.random() < .4
    avg = F(a + b, 2) if by_time else F(2 * a * b, a + b)
    return _qc(f"A driver goes {a} miles per hour for half of the {'time' if by_time else 'distance'} of a trip and {b} miles per hour for the other half of the {'time' if by_time else 'distance'}.", "The average speed for the whole trip, in miles per hour", dec(F(a + b, 2)), [(avg, F(a + b, 2))],
               "Average speed is total distance over total time.", "Half the distance and half the time are not the same: more time is spent at the slower speed.", f"The average is {dec(F(a + b, 2))}, because the times are equal." if by_time else f"More of the time is spent at {min(a, b)}, so the average is below {dec(F(a + b, 2))}.")


@gre("quant.algebra.inequalities", 3, "test numbers above and below 1")
def qc_product_or_sum(r):
    v, w = r.choice([("x", "y"), ("a", "b"), ("p", "q"), ("m", "n")])
    how, k = r.randrange(3), r.randrange(2, 10)
    given, xs = ((f"{v} > 0 \\text{{ and }} {w} > 0", [F(i, 2) for i in range(1, 12)]), (f"{v} > {k} \\text{{ and }} {w} > {k}", [k + F(i, 2) for i in range(1, 12)]), (f"0 < {v} < 1 \\text{{ and }} 0 < {w} < 1", [F(i, 8) for i in range(1, 8)]))[how]
    return _qc(f"${given}$", f"${v}{w}$", f"${v} + {w}$", [(x * y, x + y) for x in xs for y in xs], "Try small numbers, then fractions, then larger ones.", "Multiplying does not always make a number bigger. It does not when a factor is below 1.",
               ("With 1 and 1 the sum is larger. With 5 and 5 the product is.", f"Say ${v}$ is the larger of the two. Then ${v}{w} > {k}{v}$, which is at least $2{v}$, and $2{v}$ is at least ${v} + {w}$.", "The product is smaller than each number, so it is smaller than their sum.")[how])


@gre("quant.data_analysis.spread", 3, "spread does not change when everything shifts")
def qc_spread(r):
    xs = sorted(r.sample(range(3, 40), 5))
    how = r.choice(["add", "times", "pull"])
    k = r.randrange(2, 7)
    mean = F(sum(xs), 5)
    ys = [x + k for x in xs] if how == "add" else [x * k for x in xs] if how == "times" else [mean + (x - mean) / 2 for x in xs]
    if mean.denominator != 1:
        return None
    var = lambda v: sum((x - F(sum(v), 5)) ** 2 for x in v) / 5  # noqa: E731
    says = {"add": f"List L is made by adding {k} to each number in list K.", "times": f"List L is made by multiplying each number in list K by {k}.", "pull": "List L is made by moving each number in list K halfway toward the mean of list K."}[how]
    return _qc(f"List K is {', '.join(map(str, xs))}. {says}", "The standard deviation of list K", "The standard deviation of list L", [(var(xs), var(ys))], "Ask how far the numbers are from their mean, not how big they are.", "You never need to work out a standard deviation here.",
               {"add": "Every number and the mean move by the same amount, so the distances do not change.", "times": f"Every distance from the mean is multiplied by {k}.", "pull": "Every distance from the mean is halved."}[how])


@gre("quant.geometry.triangles", 3, "the third side has limits")
def qc_third_side(r):
    a, b = r.randrange(4, 12), r.randrange(4, 12)
    v = r.choice([a + b, a + b + 1, abs(a - b), max(a, b), a + b - 1])
    if a == b or not v:
        return None
    return _qc(f"A triangle has sides of length {a}, {b} and $x$.", "$x$", str(v), [(F(i, 4), v) for i in range(4 * abs(a - b) + 1, 4 * (a + b))], f"The third side is more than ${max(a, b)} - {min(a, b)}$ and less than ${a} + {b}$.", "The length need not be a whole number.", f"$x$ is between {abs(a - b)} and {a + b}. Compare every length in between with {v}.")


@gre("quant.word_problems.interest", 3, "compound interest earns interest on interest")
def qc_interest(r):
    p, rate = r.choice([500, 800, 1000, 2000]), r.choice([4, 5, 6, 8, 10])
    simple = r.choice([2 * rate, 2 * rate, 2 * rate + 1])
    return _qc(f"\\${p:,} is invested for 2 years at {rate}% a year, compounded once a year.", "The interest earned in the 2 years", f"{simple}% of \\${p:,}", [(F(p * (100 + rate) ** 2, 10000) - p, F(p * simple, 100))], f"Two years at {rate}% is a factor of ${dec(F(100 + rate, 100))}^2$.", f"Two years at {rate}% earns a little more than {2 * rate}%, and it is worth checking how much.",
               f"${dec(F(100 + rate, 100))}^2 = {dec(F((100 + rate) ** 2, 10000))}$, so the interest is {pct(F((100 + rate) ** 2, 100) - 100)} of the start, against {simple}%.")


@gre("quant.arithmetic.exponents", 3, "compare powers with one exponent")
def qc_two_powers(r):
    (a, p), (b, q0) = r.sample([(2, 3), (3, 2), (2, 5), (5, 2), (4, 3), (3, 4), (2, 7), (7, 2)], 2)
    n = r.choice([4, 5, 6, 10, 20])
    if (a**p) == (b**q0) or not .6 < F(a**p, b**q0) < 1.8:
        return None
    return _qc("", f"${a}^{{{p * n}}}$", f"${b}^{{{q0 * n}}}$", [(a ** (p * n), b ** (q0 * n))], f"Both exponents are multiples of {n}. Write each as something to the power {n}.", "The larger exponent does not always win.", f"$({a}^{p})^{{{n}}} = {a**p}^{{{n}}}$ and $({b}^{q0})^{{{n}}} = {b**q0}^{{{n}}}$. Compare {a**p} and {b**q0}.")


@gre("quant.data_analysis.probability", 3, "when chances may be added")
def qc_either(r):
    p, q0 = r.sample([F(1, 2), F(1, 3), F(1, 4), F(1, 5), F(2, 5), F(3, 10), F(1, 6)], 2)
    how = r.randrange(3)
    says = (" Events R and S are independent.", " Events R and S cannot both happen.", "")[how]
    both = ([p * q0], [F(0)], [F(0), p * q0, min(p, q0)])[how]                          # the chance that R and S both happen
    return _qc(f"The probability of event R is {m(p)} and the probability of event S is {m(q0)}.{says}", "The probability that at least one of R and S happens", m(p + q0), [(p + q0 - x, p + q0) for x in both], "Adding the two counts the case where both happen twice.",
               "You can add two chances only when both cannot happen at once. Independent does not mean that.",
               (f"Both happen with probability ${num(p * q0)}$, so the chance of at least one is ${num(p + q0 - p * q0)}$, less than the sum.", "Both cannot happen, so nothing is counted twice and the chance is exactly the sum.",
                "If both can happen, the chance is less than the sum. If they cannot, it equals the sum. The question does not say which.")[how])


@gre("quant.arithmetic.number_properties", 3, "an even power hides the sign")
def qc_square_known(r):
    a, k = r.randrange(2, 13), r.randrange(0, 4)
    given, xs, b = r.choice([(f"$x^2 = {a * a}$", [a, -a], a), (f"$x^2 = {a * a}$", [a, -a], a + k + 1), (f"$x^3 = {-(a**3)}$" if a < 6 else f"$x^2 = {a * a}$", [-a] if a < 6 else [a, -a], 0)])
    return _qc(given, "$x$", str(b), [(x, b) for x in xs], "List every value $x$ can have.", "A square has two roots. A cube has one.", f"$x$ is {' or '.join(m(x) for x in xs)}. Compare each with {b}.")


@gre("quant.algebra.coordinate", 3, "distance by the square of the sides")
def qc_which_is_farther(r):
    p, q0 = [(r.randrange(-8, 9), r.randrange(-8, 9)) for _ in range(2)]
    d = [x * x + y * y for x, y in (p, q0)]
    if 0 in d or p == q0 or abs(d[0] - d[1]) > 12 or isqrt(d[0]) ** 2 == d[0]:
        return None
    return _qc("", f"The distance from $({p[0]}, {p[1]})$ to the origin", f"The distance from $({q0[0]}, {q0[1]})$ to the origin", [(d[0], d[1])], "Compare the squares of the distances. No roots are needed.", "Adding the coordinates does not give the distance.", f"${p[0]**2} + {p[1]**2} = {d[0]}$ and ${q0[0]**2} + {q0[1]**2} = {d[1]}$.")
