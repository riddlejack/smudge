"""The hardest SAT and ACT maths: two ideas in one question. On the SAT these answers are typed; on the ACT they are chosen."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial, wraps
from math import cos, pi, sin

from smudge.quant.kit import Q, fr, m, num, only, pw, template

sat, act = partial(template, "sat"), partial(template, "act")
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731


def both(sat_topic, act_topic, level, skill):
    """One idea for both tests, typed on the SAT."""
    def add(fn):
        @wraps(fn)
        def typed(r):
            q = fn(r)
            if q:
                q.kind = "number"
            return q
        sat(sat_topic, level, skill)(typed)
        return act(act_topic, level, skill)(fn)
    return add


@both("math.advanced_math.nonlinear_equations", "math.algebra.quadratics", 4, "no real solutions means a negative discriminant")
def smallest_with_no_solution(r):
    a, b = r.randrange(1, 6), r.randrange(5, 28)
    edge = F(b * b, 4 * a)
    key = edge.numerator // edge.denominator + 1
    if key > 120 or (WHOLE(edge) and a == 1 and b % 4 == 0):
        return None
    lead = "" if a == 1 else str(a)
    return Q(f"${lead}x^2 - {b}x + c = 0$\n\nIn the given equation, $c$ is a constant. The equation has no real solutions. What is the least possible integer value of $c$?", key, next(c for c in range(1, 500) if min(a * F(t, 2 * a) ** 2 - b * F(t, 2 * a) + c for t in range(0, 2 * b + 1)) > 0), ok=WHOLE,
             wrong=[(key - 1, "The equation still has a real solution for this value."), (key + 1, "This value works, but a smaller integer works too."), (b * b, "Uses $b^2$ alone. The discriminant is $b^2 - 4ac$."), (F(b * b, 4) if a > 1 else F(b * b, 2), "Leaves out the number in front of $x^2$." if a > 1 else "Divides by 2 instead of 4."), (F(b, 2), "This is half of the coefficient of $x$."), (F(b * b // a) if a > 1 else F(b), "Leaves out the 4 in the discriminant." if a > 1 else "This is the coefficient of $x$ without its sign.")],
             step=f"No real solutions means a negative discriminant: ${b}^2 - 4({a})c < 0$.", trap="A discriminant of exactly 0 gives one real solution, so it does not count.", full=f"${b * b} < {4 * a}c$, so $c > {num(edge)}$" + (f", which is about {float(edge):.2f}" if not WHOLE(edge) else "") + f". The least integer greater than that is {key}.", how="Used the discriminant, then checked the lowest point of the parabola for each integer.")


@both("math.geometry_trig.right_triangles_trig", "math.geometry.trig", 4, "an equilateral triangle hides two 30-60-90 triangles")
def height_of_equal_sides(r):
    k, ask = r.randrange(3, 40), r.random() < .5
    if ask:
        st, key, chk = f"The height of an equilateral triangle is ${k}\\sqrt{{3}}$ centimeters. What is the perimeter, in centimeters, of the triangle?", 6 * k, only(3 * s for s in range(1, 200) if 3 * s * s == 4 * 3 * k * k)
        W = [(3 * k, "Uses half of a side as the whole side."), (2 * k, "This is the length of one side."), (9 * k, "Takes the side to be 3 times the short leg. It is 2 times."), (4 * k, "Adds only two of the three sides."), (12 * k, "Doubles the side one time too many.")]
    else:
        st, key, chk = f"An equilateral triangle has a perimeter of {6 * k} centimeters. The height of the triangle is $h\\sqrt{{3}}$ centimeters. What is the value of $h$?", k, only(h for h in range(1, 200) if h * h * 3 + k * k == 4 * k * k)
        W = [(2 * k, "This is the length of one side."), (3 * k, "This is half of the perimeter."), (F(3 * k, 2), "Divides the perimeter by 4 instead of by 6."), (4 * k, "Doubles the side instead of halving it."), (F(k, 2), "Halves the side twice.")]
    return Q(st, key, chk, wrong=W, step=f"The height cuts the triangle into two 30-60-90 triangles, and the short leg is half of a side.", trap="The height is $\\sqrt{3}$ times half of a side, not $\\sqrt{3}$ times the whole side.",
             full=(f"Half of a side is {k}, so a side is {2 * k} and the perimeter is {6 * k}." if ask else f"A side is {6 * k} ÷ 3 = {2 * k}. Half of that is {k}, so the height is ${k}\\sqrt{{3}}$."), how="Used the 30-60-90 ratio, then the Pythagorean theorem.")


@both("math.advanced_math.nonlinear_functions", "math.functions.exponential_log", 4, "find the multiplier when a step is skipped")
def skip_a_step(r):
    a, b = r.choice([F(1, 2), 1, 2, 3, 4, 5, 6]), r.choice([2, 3, 4, 5])
    f = lambda x: a * F(b) ** x  # noqa: E731
    p, q, want = r.choice([(1, 3, 4), (1, 3, 5), (2, 4, 5), (1, 4, 5), (2, 4, 1), (2, 5, 6)])
    if a == b or f(want) > 9000 or not all(WHOLE(f(t)) for t in (p, q, want)):
        return None
    g = q - p
    chk = f(q) * only(F(t) for t in range(1, 20) if f(p) * t**g == f(q)) ** (want - q)
    return Q(f"The function $f$ is defined by $f(x) = ab^x$, where $a$ and $b$ are positive constants. If $f({p}) = {num(f(p))}$ and $f({q}) = {num(f(q))}$, what is the value of $f({want})$?", f(want), chk, ok=WHOLE,
             wrong=[(f(q) + (want - q) * F(f(q) - f(p), g), "Uses a constant amount of change. This function changes by a constant factor."), (f(q) * F(b) ** (g * (want - q)), f"Uses the factor for {g} steps as the factor for 1 step."), (f(q) * b * (want - q) if want - q > 1 else None, "Multiplies by the factor only once and then by the number of steps."), (f(q) - f(p), "This is the difference of the two given values."), (F(f(q), g) * (want if want > 0 else 1), "Divides by the number of steps instead of taking a root."), (f(want) * b, "Goes one step too far."), (f(want - 1) if want > 1 else a, "Stops one step too early." if want > 1 else "This is the value at $x = 0$.")],
             step=f"From $x = {p}$ to $x = {q}$ there are {g} steps, so ${pw('b', g)} = {num(f(q) / f(p))}$ and $b = {b}$.", trap="The factor you get by dividing covers more than one step.", full=(f"Multiply by {b} for each step after $x = {q}$: ${num(f(q))} \\times " + " \\times ".join([str(b)] * (want - q)) + f" = {num(f(want))}$." if want > q else f"Go back one step from $x = {p}$: ${num(f(p))} \\div {b} = {num(f(want))}$."), how="Found the constants, then stepped from one given value to the other.")


@both("math.problem_solving_data.one_variable_data", "math.essential.average_median", 4, "turn a change in the mean into a total")
def two_more_values(r):
    n, A, k = r.randrange(5, 16), r.randrange(20, 70), r.choice([2, 3])
    B = A + r.choice([-3, -2, -1, 1, 2, 3])
    s = F((n + 2) * B - n * A, 1 + k)
    if not WHOLE(s) or s < 6:
        return None
    return Q(f"The mean of {n} numbers is {A}. When two more numbers are added to the list, the mean of all {n + 2} numbers is {B}. If one of the two added numbers is {'twice' if k == 2 else '3 times'} the other, what is the smaller of the two added numbers?", s, only(t for t in range(1, 400) if F(n * A + t + k * t, n + 2) == B), ok=WHOLE,
             wrong=[(k * s, "This is the larger of the two numbers."), ((1 + k) * s, "This is the sum of the two numbers."), (F((n + 1) * B - n * A, 1 + k), "Counts only one new number in the new total."), (F((1 + k) * s, 2), "Splits the sum equally, but one number is greater."), (F(2 * B, 1 + k), "Uses only the new mean. The two numbers also have to move the mean of the others."), (F((1 + k) * s, k), f"Divides the sum by {k} instead of by {1 + k}."), (B, "This is the new mean.")],
             step=f"The two added numbers have a sum of ${n + 2} \\times {B} - {n} \\times {A} = {num((1 + k) * s)}$.", trap="Work with totals. Two means cannot be subtracted directly.", full=f"If the smaller is $x$, then $x + {k}x = {num((1 + k) * s)}$, so ${1 + k}x = {num((1 + k) * s)}$ and $x = {num(s)}$.", how="Used the totals, then tried every whole number.")


@act("math.functions.trig_functions", 4, "count the solutions of a trigonometric equation")
def how_many_angles(r):
    A, k, fn = r.choice([2, 3, 4, 5]), r.choice([2, 3, 4, 5]), r.choice(["sin", "cos"])
    c = r.choice([-1, 1]) * r.randrange(1, A)
    g = lambda x: A * (sin if fn == "sin" else cos)(k * x) - c  # noqa: E731
    N = 7200
    v = [g(2 * pi * (t + .37) / N) for t in range(N + 1)]
    chk = sum((x > 0) != (y > 0) for x, y in zip(v, v[1:]))
    arg = f"{k}x"
    return Q(f"How many values of $x$, where $0 \\le x < 2\\pi$, satisfy the equation ${A}\\{fn}({arg}) = {c}$?", 2 * k, chk, wrong=[(k, "Counts one solution in each cycle. Every cycle has two."), (4 * k, "Counts four solutions in each cycle. Every cycle has two."), (2, f"Leaves out that the graph has {k} full cycles in this interval."), (0, "The value is between the lowest and the highest points of the graph, so there are solutions."), (2 * k + 1, "Counts one end of the interval as an extra solution."), (A * k if A * k not in (k, 2 * k, 4 * k) else None, f"Multiplies the {A} and the {k}. The {A} changes the height, not the number of cycles.")],
             step=f"The graph of $y = {A}\\{fn}({arg})$ has {k} full cycles from 0 to $2\\pi$.", trap="There is no need to solve for $x$. Count how often the graph crosses one height.", full=f"{m(c)} is between $-{A}$ and ${A}$, so the graph crosses that height twice in every cycle: $2 \\times {k} = {2 * k}$.", how="Counted by cycles, then counted the crossings numerically.")


@act("math.functions.sequences", 4, "the sum of an endless geometric series")
def endless_sum(r):
    a, q = r.randrange(2, 40), r.choice([F(1, 2), F(1, 3), F(2, 3), F(1, 4), F(3, 4), F(2, 5), F(3, 5), F(1, 5)])
    S = a / (1 - q)
    if not WHOLE(S) or not WHOLE(a * q):
        return None
    run, t = F(0), F(a)
    for _ in range(90):
        run, t = run + t, t * q
    return Q(f"The sum of an infinite geometric series with first term $a$ and common ratio $r$, where $-1 < r < 1$, is $\\frac{{a}}{{1 - r}}$. The first two terms of an infinite geometric series are ${a}$ and ${num(a * q)}$. What is the sum of the series?", S, round(run), ok=WHOLE,
             wrong=[(a + a * q, "Adds only the first two terms."), (a / q, "Divides by the ratio instead of by 1 minus the ratio."), (a * q / (1 - q), "Leaves out the first term."), (a * (1 - q) if WHOLE(a * (1 - q)) else None, "Multiplies by 1 minus the ratio instead of dividing."), (a + a * q + a * q * q, "Adds only the first three terms."), (F(a) / (1 + q), "Adds the ratio to 1 instead of subtracting it."), (2 * a if q != F(1, 2) else 3 * a, "Uses a ratio of $\\frac{1}{2}$." if q != F(1, 2) else "Uses a ratio of $\\frac{2}{3}$.")],
             step=f"The common ratio is ${fr(num(a * q), a)} = {num(q)}$.", trap="Find the ratio by dividing the second term by the first, not the other way around.", full=f"${num(F(a))} \\div (1 - {num(q)}) = {a} \\div {num(1 - q)} = {num(S)}$.", how="Used the formula, then added 90 terms.")
