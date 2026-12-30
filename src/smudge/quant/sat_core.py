"""SAT Math templates: more algebra, advanced math and geometry. Where the ACT asks the same thing, the idea is registered for both."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from math import isqrt

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, par, people, poly, same, signed, surd, template, two, usd

sat, act = partial(template, "sat"), partial(template, "act")
ALG, ADV, GEO = "math.algebra", "math.advanced_math", "math.geometry_trig"
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731
_line = lambda k, b: f"$y = {lin(k, b)}$"  # noqa: E731


# ---- linear equations ----
@sat(f"{ALG}.linear_one", 1, "undo a coupon and a count")
def coupon_and_count(r):
    n, p, d = r.randrange(4, 13), r.randrange(6, 30), r.randrange(10, 70, 5)
    if n * p - d < 15:
        return None
    who, thing = r.choice([("A teacher", "calculator"), ("A coach", "jersey"), ("A gardener", "rose bush")])
    many = thing + ("es" if thing.endswith("sh") else "s")
    return Q(f"{who} bought {n} {many} that each had the same price and used a coupon for {usd(d)} off the entire purchase. The cost after the coupon was {usd(n * p - d)}. What was the original price, in dollars, of 1 {thing}?", p, only(k for k in range(1, 200) if n * k - d == n * p - d), kind="number",
             step=f"Add the coupon back first: {n * p - d} + {d} = {n * p}.", trap="The coupon was taken off the whole purchase, so add it back before you divide.", full=f"${n}p - {d} = {n * p - d}$, so ${n}p = {n * p}$ and $p = {p}$.", how="Solved the equation, then tried every whole number price.")


@sat(f"{ALG}.linear_one", 2, "find a whole expression without solving")
@act("math.algebra.linear", 2, "find a whole expression without solving")
def multiple_of_what_you_know(r):
    a, b, k = r.randrange(2, 8), r.choice([-1, 1]) * r.randrange(1, 9), r.randrange(2, 6)
    rhs, e = r.randrange(5, 30), r.choice([-1, 1]) * r.randrange(1, 12)
    x = F(rhs - b, a)
    if x.denominator == 1 or x <= 0:
        return None
    key = k * rhs + e
    return Q(f"If ${lin(a, b)} = {rhs}$, what is the value of ${lin(k * a, k * b + e)}$?", key, k * a * x + k * b + e, ok=WHOLE,
             wrong=[(k * rhs, f"Multiplies by {k} but leaves out the {'extra' if e > 0 else 'missing'} {abs(e)}."), (k * rhs - e, "Moves the extra number the wrong way."), (rhs + e, f"Leaves out the multiplication by {k}."), (k * (rhs + e), f"Adds the extra number before multiplying by {k}."), (k * rhs + k * b + e, "Multiplies only the $x$ term and then adds the constant again.")],
             step=f"${lin(k * a, k * b + e)}$ is {k} times ${lin(a, b)}$, {'plus' if e > 0 else 'minus'} {abs(e)}.", trap="There is no need to find $x$, which is a fraction here.", full=f"${k}({lin(a, b)}) {signed(e)} = {k}({rhs}) {signed(e)} = {key}$.", how="Scaled the equation, then solved for $x$ and substituted.")


@sat(f"{ALG}.linear_two", 1, "put in one value and solve for the other")
def one_value_gives_the_other(r):
    a, b, x, y = r.choice([F(3, 2), F(5, 2), F(2), F(3), F(4)]), r.randrange(3, 10), r.randrange(4, 30, 2), r.randrange(3, 16)
    t = a * x + b * y
    if a == b or x == y:
        return None
    s1, s2, u, w = r.choice([("small shelves", "large shelves", "s", "a carpenter can build in one week"), ("short songs", "long songs", "s", "a radio station can play in one evening"), ("cats", "dogs", "c", "a shelter can care for on a given day")])
    v2 = "d" if s2 == "dogs" else "g"
    return Q(f"$${dec(a)}{u} + {b}{v2} = {dec(t)}$$\n\nThe given equation describes the relationship between the number of {s1}, ${u}$, and the number of {s2}, ${v2}$, that {w}. If the number of {s2} is {y}, what is the number of {s1}?".replace("$$", "$"), x, only(k for k in range(0, 200) if a * k + b * y == t), kind="number",
             step=f"Put {y} in for ${v2}$ and solve for ${u}$.", trap=f"Check which letter stands for {s2}.", full=f"${dec(a)}{u} + {b * y} = {dec(t)}$, so ${dec(a)}{u} = {dec(a * x)}$ and ${u} = {x}$.", how="Substituted and solved, then tried every whole number.")


@sat(f"{ALG}.linear_two", 2, "write a line from its slope and a point")
@act("math.geometry.coordinate", 2, "write a line from its slope and a point")
def line_through_a_point(r):
    k, x1, y1 = F(r.choice([-3, -2, -1, 1, 2, 3]), r.choice([2, 3, 4])), r.choice([-1, 1]) * r.randrange(2, 13), r.choice([-1, 1]) * r.randrange(1, 10)
    b = y1 - k * x1
    if k.denominator == 1 or b.denominator != 1 or b == 0 or b == y1:
        return None
    b2 = x1 - k * y1
    return Q(f"In the $xy$-plane, line $t$ has a slope of ${num(k)}$ and passes through the point $({x1}, {y1})$. Which equation defines line $t$?", _line(k, b), _line(F((y1 + k) - y1), (y1 + k) - k * (x1 + 1)),
             wrong=[(_line(k, y1), f"Uses {m(y1)} as the $y$-intercept, but the point is not on the $y$-axis."), (_line(k, y1 + k * x1), "Has a sign error when solving for the $y$-intercept."), (_line(k, b2) if b2.denominator == 1 else None, "Swaps the coordinates of the point."), (_line(-1 / k, y1 + F(x1) / k) if (y1 + F(x1) / k).denominator == 1 else None, "This line passes through the point but is perpendicular to line $t$."), (_line(x1, y1), "Uses the point as the slope and the intercept.")],
             step=f"Put the point into $y = {lin(k, 0)} + b$ and solve for $b$.", trap="A point gives you the $y$-intercept only when its $x$-coordinate is 0.", full=f"${y1} = {num(k)}({x1}) + b$, so $b = {num(b)}$. The line is {_line(k, b)}.", how="Solved for the intercept, then rebuilt the line from the point one step over.")


@sat(f"{ALG}.linear_functions", 3, "a first unit priced differently from the rest")
def first_hour_costs_more(r):
    a, k = r.randrange(40, 120, 5), r.randrange(15, 60, 5)
    if a <= k + 5 or a == 2 * k:
        return None
    who, unit = r.choice([("A plumber", "hour"), ("A tutor", "session"), ("A boat rental", "hour")])
    f = lambda c1, c0: f"$f(x) = {lin(c1, c0, 'x')}$"  # noqa: E731
    bill = lambda n: a + sum(k for _ in range(n - 1))  # noqa: E731
    opts = [(k, a - k, ""), (k, a, f"Charges {usd(a)} for the first {unit} and then {usd(k)} for the same {unit} again."), (a, k, f"Charges {usd(a)} for every {unit}."), (k, a + k, f"Adds the {usd(k)} it should take away: this gives {usd(a + 2 * k)} for 1 {unit}."), (a - k, k, "Swaps the rate and the fixed part.")]
    return Q(f"{who} charges {usd(a)} for the first {unit} and {usd(k)} for each additional {unit}. Which function $f$ gives the total charge, in dollars, for $x$ {unit}s, where $x$ is a positive integer?", f(k, a - k), f(*only((p, q) for p, q, _ in opts if all(p * n + q == bill(n) for n in (1, 2, 5)))),
             wrong=[(f(p, q), w) for p, q, w in opts[1:]],
             step=f"For $x$ {unit}s, only $x - 1$ of them cost {usd(k)}.", trap=f"Test the choice with $x = 1$. It has to give {usd(a)}.", full=f"$f(x) = {a} + {k}(x - 1) = {lin(k, a - k)}$.", how="Built the function, then compared it with bills added up one at a time.")


@sat(f"{ALG}.linear_functions", 1, "read a starting value from a graph")
def start_of_the_line(r):
    b, k = r.randrange(10, 40, 5), r.choice([5, 10])
    down = r.random() < .5
    if down:
        b, k = b + 40, -5
    who, x, yl = r.choice([("the amount of water, in gallons, in a tank $x$ minutes after a valve is opened", "Time (minutes)", "Water (gallons)"), ("the number of books a class has read $x$ weeks after a contest begins", "Weeks", "Books read")][:1 if down else 2])
    if b == abs(k):
        return None
    noun = "gallons" if "water" in who else "books"
    x2 = 4
    key, y2 = b, b + k * x2
    T = lambda v: f"{v}"  # noqa: E731
    say = {"gallons": lambda t: f"There were {t} gallons in the tank when the valve was opened.", "books": lambda t: f"The class had read {t} books when the contest began."}[noun]
    rate = {"gallons": f"The amount of water {'decreases' if down else 'increases'} by {b} gallons each minute.", "books": f"The class reads {b} books each week."}[noun]
    end = {"gallons": f"It takes {b} minutes for the tank to be {'empty' if down else 'full'}.", "books": f"The contest lasts {b} weeks."}[noun]
    return Q(f"The graph shows {who}. What is the best interpretation of the $y$-intercept of the graph?", say(key), say(y2 - k * x2),
             wrong=[(rate, "This describes a rate, which is the slope."), (end, "This is a time, and time is on the $x$-axis."), (say(y2), f"This is the value at $x = {x2}$, not at $x = 0$.")],
             figure={"kind": "plot", "functions": [{"expr": f"{k}*x + {b}".replace("+ -", "- "), "domain": [0, 8]}], "points": [{"x": 0, "y": b, "label": f"(0, {b})"}, {"x": x2, "y": y2, "label": f"({x2}, {y2})"}], "x": {"min": 0, "max": 9, "step": 1, "label": x}, "y": {"min": 0, "max": max(b, b + 8 * k) // 10 * 10 + 10, "step": 10, "label": yl}},
             step="The $y$-intercept is the value when $x = 0$, at the start.", trap="The slope tells how fast it changes. The $y$-intercept tells where it starts.", full=f"The line meets the $y$-axis at (0, {b}), so the value at time 0 is {b}.", how="Read the intercept, then checked it from the second point and the slope.")


@sat(f"{ALG}.systems", 1, "a solution is where the graphs cross")
@act("math.algebra.systems", 1, "a solution is where the graphs cross")
def where_two_lines_cross(r):
    x0, y0 = r.choice([-4, -3, -2, 2, 3, 4]), r.choice([-4, -3, -2, 2, 3, 4])
    k1, k2 = r.sample([-2, -1, 1, 2, F(1, 2), F(-1, 2)], 2)
    b1, b2 = y0 - k1 * x0, y0 - k2 * x0
    if x0 == y0 or not (WHOLE(b1) and WHOLE(b2)) or max(abs(b1), abs(b2)) > 6 or 0 in (b1, b2):
        return None
    p = lambda x, y: f"$({num(x)}, {num(y)})$"  # noqa: E731
    e = lambda k, b: f"{dec(k)}*x + {dec(b)}".replace("+ -", "- ")  # noqa: E731
    xs = F(b2 - b1, k1 - k2) if k1 != k2 else None
    return Q("The graph of a system of two linear equations is shown. What is the solution $(x, y)$ to the system?", p(x0, y0), p(xs, k1 * xs + b1),
             wrong=[(p(y0, x0), "Swaps the coordinates."), (p(0, b1), "This is where one line crosses the $y$-axis."), (p(0, b2), "This is where one line crosses the $y$-axis."), (p(-x0, y0), "Has the wrong sign on the $x$-coordinate."), (p(x0, -y0), "Has the wrong sign on the $y$-coordinate.")],
             figure={"kind": "plot", "functions": [{"expr": e(k1, b1)}, {"expr": e(k2, b2)}], "x": {"min": -7, "max": 7, "step": 1}, "y": {"min": -7, "max": 7, "step": 1}, "equal": True},
             step="The solution is the one point that is on both lines.", trap="Read the $x$-coordinate first, along the horizontal axis.", full=f"The lines cross at {p(x0, y0)}. Both equations are true there.", how="Placed the crossing point, then solved the two equations.")


@sat(f"{ALG}.systems", 3, "parallel lines have no point in common")
@act("math.algebra.systems", 3, "parallel lines have no point in common")
def lines_that_never_meet(r):
    a, b, k = r.randrange(2, 9), r.choice([-1, 1]) * r.randrange(2, 10), r.choice([F(3, 2), F(5, 2), 2, 3, F(1, 2), F(2, 3), 4])
    a2, p = a * k, b * k
    c1, c2 = r.randrange(5, 30), r.randrange(5, 60)
    if not WHOLE(a2) or not WHOLE(p) or c2 == c1 * k or a == abs(b) or a2 == a:
        return None
    return Q(f"${two(a, b)} = {c1}$\n\n${poly([a2, 0])} + py = {c2}$\n\nIn the given system of equations, $p$ is a constant. If the system has no solution, what is the value of $p$?", p, only(q for q in range(-60, 61) if a * q == b * a2), ok=WHOLE,
             wrong=[(-p, "Has the wrong sign. These lines would cross."), (F(b), "Leaves out the change in the $x$-coefficient."), (a2 if a2 != p else None, "Copies the coefficient of $x$."), (b + a2 - a, "Adds the difference of the $x$-coefficients. Coefficients of parallel lines are multiples of each other."), (F(b * c2, c1), "Scales by the constants on the right instead of by the coefficients of $x$."), (F(b, k), "Scales the wrong way.")],
             step=f"The $x$-coefficient is multiplied by ${num(k)}$, so the $y$-coefficient must be as well.", trap="No solution needs matching coefficients and constants that do not match.", full=f"$p = {num(k)} \\times {par(b)} = {num(p)}$. The constants do not match, because ${num(k)} \\times {c1} \\ne {c2}$, so the lines are parallel.", how="Matched the ratios, then tested every whole number for equal slopes.")


@sat(f"{ALG}.systems", 2, "turn two totals into a system")
def system_from_two_totals(r):
    a, b = r.sample(range(6, 45), 2)
    x, y = r.randrange(5, 40), r.randrange(5, 40)
    n, t = x + y, a * x + b * y
    s1, s2, u, v, ctx, unit = r.choice([("adult tickets", "child tickets", "a", "c", "A museum sold a total of {n} adult and child tickets for {t}. Each adult ticket cost {a} and each child ticket cost {b}.", "usd"), ("large boxes", "small boxes", "x", "y", "A truck carries {n} boxes with a total weight of {t} pounds. Each large box weighs {a} pounds and each small box weighs {b} pounds.", "")])
    if a < b or x == y:
        a, b = max(a, b), min(a, b)
        t = a * x + b * y
    S = lambda e1, e2: f"${e1}$ and ${e2}$"  # noqa: E731
    w = usd if unit else str
    good = S(f"{u} + {v} = {n}", f"{a}{u} + {b}{v} = {t}")
    st = ctx.format(n=n, t=w(t) if unit else f"{t:,}", a=w(a), b=w(b))
    trials = [(good, a * x + b * y == t and x + y == n)]
    return Q(f"{st} Which system of equations can be used to find the number of {s1}, ${u}$, and the number of {s2}, ${v}$?", good, only(g for g, ok in trials if ok),
             wrong=[(S(f"{u} + {v} = {t}", f"{a}{u} + {b}{v} = {n}"), "Swaps the two totals."), (S(f"{u} + {v} = {n}", f"{b}{u} + {a}{v} = {t}"), f"Matches each amount with the wrong {'ticket' if unit else 'box'}."), (S(f"{u} + {v} = {n}", f"{a + b}({u} + {v}) = {t}"), "Gives every one of them both amounts."), (S(f"{a}{u} + {b}{v} = {n}", f"{u} + {v} = {a + b}"), "Uses the count where the total amount belongs.")],
             step=f"One equation counts the {'tickets' if unit else 'boxes'}, and the other adds up the {'money' if unit else 'weight'}.", trap="Keep each amount next to the letter it belongs to.", full=f"The count is ${u} + {v} = {n}$. The {'money' if unit else 'weight'} is ${a}{u} + {b}{v} = {t}$.", how="Built both equations, then checked them with the actual counts.")


# ---- inequalities ----
@sat(f"{ALG}.inequalities", 1, "write a range as an inequality")
def between_two_values(r):
    lo = r.randrange(10, 200, 5)
    hi = lo + r.randrange(10, 60, 5)
    who, v, unit = r.choice([("The temperature of a greenhouse, in degrees Fahrenheit, was always at least {lo} and at most {hi} during one day.", "t", "the temperature, in degrees Fahrenheit, at any time during that day"), ("Each day in March, a bakery sold no fewer than {lo} loaves and no more than {hi} loaves.", "n", "the number of loaves sold on any day in March"), ("During a hike, the elevation of a trail varied between {lo} feet and {hi} feet above sea level, including both values.", "h", "the elevation, in feet above sea level, at any point of the hike")])
    if "greenhouse" in who:
        lo, hi = 50 + lo % 30, 50 + lo % 30 + (hi - lo) % 40 + 5
    key = f"${lo} \\le {v} \\le {hi}$"
    return Q(f"{who.format(lo=lo, hi=hi)} Which inequality represents this situation, where ${v}$ is {unit}?", key, f"${min(lo, hi)} \\le {v} \\le {max(lo, hi)}$",
             wrong=[(f"${v} \\le {hi - lo}$", f"{hi - lo} is the distance between the two values, not a limit."), (f"${v} \\le {lo}$", f"{lo} is the least value, not the greatest."), (f"${v} \\ge {hi}$", f"{hi} is the greatest value, not the least."), (f"${v} \\le {hi}$", f"Leaves out the lower limit, {lo}.")],
             step=f"${v}$ has a least value, {lo}, and a greatest value, {hi}.", trap="Both limits have to show. One inequality sign gives only one of them.", full=f"${v}$ is {lo} or more and {hi} or less, so {key}.", how="Wrote both limits and joined them.")


@sat(f"{ALG}.inequalities", 2, "every row has to satisfy the inequality")
def table_that_fits(r):
    k, b, less = r.randrange(2, 7), r.randrange(-6, 12), r.random() < .5
    if b == 0:
        return None
    s = -1 if less else 1
    line = lambda x: k * x + b  # noqa: E731
    xs = [2, 4, 6]
    good = [line(x) + s * r.randrange(1, 6) for x in xs]
    one = [line(x) + s * r.randrange(1, 6) for x in xs]
    one[r.choice([1, 2])] -= 0
    j = r.randrange(3)
    one[j] = line(xs[j]) - s * r.randrange(1, 4)
    on = [line(x) for x in xs]
    opp = [line(x) - s * r.randrange(1, 6) for x in xs]
    T = lambda ys: "; ".join(f"$({x}, {y})$" for x, y in zip(xs, ys))  # noqa: E731
    fits = lambda ys: all((y < line(x)) if less else (y > line(x)) for x, y in zip(xs, ys))  # noqa: E731
    return Q(f"$y {'<' if less else '>'} {lin(k, b)}$\n\nFor which of the following lists are all three points $(x, y)$ solutions to the given inequality?", T(good), T(only(y for y in (good, one, on, opp) if fits(y))),
             wrong=[(T(one), f"The point $({xs[j]}, {one[j]})$ does not work: ${lin(k, b)}$ is {line(xs[j])} when $x = {xs[j]}$."), (T(on), f"These points are on the line, where $y$ equals ${lin(k, b)}$. The inequality does not include the line."), (T(opp), "All three points are on the wrong side of the line.")],
             step=f"Work out ${lin(k, b)}$ for $x = 2$, 4, and 6: {line(2)}, {line(4)}, and {line(6)}.", trap="One point that works is not enough. Check all three.", full=f"Each $y$ must be {'less' if less else 'greater'} than {line(2)}, {line(4)}, and {line(6)}, in that order. Only the points {T(good)} fit.", how="Built the list to fit, then tested every point in every choice.")


@sat(f"{ALG}.inequalities", 3, "match a shaded region to its inequality")
@act("math.algebra.inequalities", 3, "match a shaded region to its inequality")
def shaded_side(r):
    k, b = r.choice([-2, -1, 1, 2, F(1, 2), F(-1, 2)]), r.choice([-3, -2, -1, 1, 2, 3])
    above, strict = r.random() < .5, r.random() < .5
    sg = {(True, True): ">", (True, False): "\\ge", (False, True): "<", (False, False): "\\le"}
    ex = f"{dec(k)}*x + {b}".replace("+ -", "- ")
    I = lambda up, st, k_=k, b_=b: f"$y {sg[(up, st)]} {lin(k_, b_)}$"  # noqa: E731,E741
    pt = next((x, y) for x, y in ((0, b + 2), (0, b - 2)) if (y > b) == above)
    return Q(f"The shaded region shown represents all the solutions to a linear inequality. {'Points on the dashed line are not solutions.' if strict else 'Points on the solid line are also solutions.'} Which inequality is it?", I(above, strict), I(pt[1] > k * pt[0] + b, strict),
             wrong=[(I(not above, strict), f"Shades the other side. Test the point $({pt[0]}, {pt[1]})$, which is in the shaded region."), (I(above, not strict), "The line itself is " + ("not part of the solutions." if strict else "part of the solutions.")), (I(above, strict, -k), "The line slopes the other way."), (I(not above, not strict), "Has the wrong side and the wrong kind of line.")],
             figure={"kind": "plot", "functions": [{"expr": ex, "dash": strict}], "regions": [{"where": f"y {'>' if above else '<'} {ex}"}], "x": {"min": -6, "max": 6, "step": 1}, "y": {"min": -6, "max": 6, "step": 1}, "equal": True},
             step=f"The line is $y = {lin(k, b)}$, and the region {'above' if above else 'below'} it is shaded.", trap=f"A {'dashed' if strict else 'solid'} line means the sign is " + ('$<$ or $>$' if strict else '$\\le$ or $\\ge$') + ".", full=f"The line crosses the $y$-axis at {m(b)} with a slope of {m(k)}. Above the line, $y$ is greater. So the inequality is {I(above, strict)}.", how="Read the line and the side, then tested a point in the shaded region.")


@sat(f"{ALG}.inequalities", 2, "two limits at once")
@act("math.algebra.inequalities", 2, "two limits at once")
def two_limits_at_once(r):
    a, b = r.sample([8, 9, 10, 11, 12, 14, 15, 16, 18], 2)
    H, x = r.choice([15, 18, 20, 25, 30]), r.randrange(3, 10)
    M = (a * (H // 2) + b * (H // 2)) // 10 * 10
    who, pro, _ = people(r)[0]
    j1, j2 = r.choice([("tutoring", "babysitting"), ("mowing lawns", "walking dogs"), ("working at a café", "giving piano lessons")])
    S = lambda s1, s2, p=a, q=b: f"$x + y {s1} {H}$ and ${p}x + {q}y {s2} {M}$"  # noqa: E731
    good = S("\\le", "\\ge")
    sign = {"at most": "\\le", "at least": "\\ge"}
    return Q(f"{who} earns {usd(a)} per hour {j1} and {usd(b)} per hour {j2}. {pro.capitalize()} can work at most {H} hours this week and wants to earn at least {usd(M)}. Which system of inequalities represents this situation, where $x$ is the number of hours spent {j1} and $y$ is the number of hours spent {j2}?", good, S(sign["at most"], sign["at least"]),
             wrong=[(S("\\ge", "\\le"), "Turns both signs around. \"At most\" means $\\le$, and \"at least\" means $\\ge$."), (S("\\le", "\\le"), f"Says {pro} earns no more than {usd(M)}."), (S("\\ge", "\\ge"), f"Says {pro} works {H} hours or more."), (S("\\le", "\\ge", b, a), "Matches each hourly rate with the wrong job.")],
             step=f"Hours: $x + y \\le {H}$. Money: ${a}x + {b}y \\ge {M}$.", trap="\"At least\" sounds small but means that number or more.", full=f"At most {H} hours gives $\\le$. At least {usd(M)} gives $\\ge$. Each rate goes with its own job.", how="Translated each phrase, then matched the signs to the words.")


# ---- equivalent expressions ----
@sat(f"{ADV}.equivalent", 2, "expand and combine")
@act("math.algebra.quadratics", 2, "expand and combine")
def expand_then_combine(r):
    a, b, d, e = r.randrange(2, 6), r.choice([-1, 1]) * r.randrange(2, 9), r.randrange(2, 9), r.choice([-1, 1]) * r.randrange(2, 9)
    if d == abs(e):
        return None
    # a(x^2 + b) + (x + d)(x + e)
    P = lambda *k: f"${poly(k)}$"  # noqa: E731
    key = (a + 1, d + e, a * b + d * e)
    val = lambda x: a * (x * x + b) + (x + d) * (x + e)  # noqa: E731
    c0 = val(F(0))
    c2 = (val(F(1)) + val(F(-1))) / 2 - c0
    return Q(f"Which expression is equivalent to ${a}(x^2 {signed(b)}) + (x + {d})(x {signed(e)})$?", P(*key), P(c2, val(F(1)) - c2 - c0, c0),
             wrong=[(P(a + 1, 0, a * b + d * e), "Leaves out the middle terms when multiplying the two binomials."), (P(a + 1, d + e, b + d * e), f"Multiplies only $x^2$ by {a}, not the {abs(b)}."), (P(a + 1, d + e, a * b + d + e), "Adds the constants of the binomials instead of multiplying them."), (P(a + 1, d - e, a * b + d * e), "Has the wrong sign on one of the middle terms."), (P(a, d + e, a * b + d * e), "Loses the $x^2$ from the product of the binomials.")],
             step=f"Distribute the {a}, multiply the binomials, and then combine like terms.", trap="Multiplying two binomials gives four terms, and two of them have an $x$.", full=f"${poly([a, 0, a * b])} + {poly([1, d + e, d * e])} = {poly(key)}$.", how="Multiplied out, then rebuilt the expression from its values at −1, 0 and 1.")


@sat(f"{ADV}.equivalent", 3, "add fractions with different denominators")
def add_two_fractions(r):
    a, b = r.randrange(2, 9), r.randrange(2, 9)
    p, q = r.randrange(2, 9), r.randrange(2, 9)
    if p == q or a == b:
        return None
    # p/(x-a) + q/(x+b)
    D = f"(x - {a})(x + {b})"
    f = lambda t, d=D: f"${fr(t, d)}$"  # noqa: E731
    top = lin(p + q, p * b - q * a)
    if p * b == q * a or not same(lambda x: F(p) / (x - a) + F(q) / (x + b), lambda x: ((p + q) * x + p * b - q * a) / ((x - a) * (x + b)), (11, 13, 17, F(1, 2))):
        return None
    return Q(f"Which expression is equivalent to ${fr(p, f'x - {a}')} + {fr(q, f'x + {b}')}$, where $x > {a}$?", f(top), f(lin(p + q, F(p + q) * -0 + p * b - q * a)),
             wrong=[(f(str(p + q)), "Adds the numerators without changing them to match the new denominator."), (f(p + q, lin(2, b - a)), "Adds the numerators and adds the denominators."), (f(lin(p + q, q * b - p * a)), "Multiplies each numerator by its own denominator instead of the other one."), (f(lin(p + q, p * b + q * a)), f"Loses the minus sign in $x - {a}$.")],
             step=f"Write both fractions over ${D}$.", trap="Each numerator is multiplied by the denominator of the other fraction.", full=f"${fr(f'{p}(x + {b}) + {q}(x - {a})', D)} = {fr(top, D)}$.", how="Used a common denominator, then compared both sides at four values of $x$.")


@sat(f"{ADV}.equivalent", 3, "match coefficients of two equal expressions")
def match_the_coefficients(r):
    p, q = r.randrange(2, 8), r.randrange(2, 8)
    a, b, d = r.randrange(2, 7), r.randrange(2, 9), r.randrange(2, 9)
    # (ax + b)(dx - q) = Ax^2 + kx - bq
    k = b * d - a * q
    if k == 0 or a == d:
        return None
    fits = [(b2, q2) for b2 in range(1, 100) for q2 in range(1, 100) if b2 * q2 == b * q and b2 == b]
    return Q(f"$({a}x + {b})({d}x - c) = {a * d}x^2 {signed(k)}x - {b * q}$\n\nThe given equation is true for all values of $x$, where $c$ is a constant. What is the value of $c$?".replace(f" {signed(k)}x", f" {signed(k)}x" if abs(k) != 1 else (" + x" if k > 0 else " - x")), q, only(q2 for b2, q2 in fits if b2 * d - a * q2 == k), kind="number",
             step="Both sides are the same expression, so the constant terms are equal.", trap="Matching the constant terms is quicker than multiplying everything out, but check it with the $x$ terms.", full=f"The constant terms give $-{b}c = -{b * q}$, so $c = {q}$. The $x$ terms agree: ${b * d} - {a * q} = {k}$.", how="Matched the constants, then checked the coefficient of x.")


# ---- nonlinear equations ----
@sat(f"{ADV}.nonlinear_equations", 3, "solve a quadratic that does not factor")
@act("math.algebra.quadratics", 3, "solve a quadratic that does not factor")
def roots_with_a_radical(r):
    h, n = r.choice([-1, 1]) * r.randrange(2, 9), r.choice([2, 3, 5, 6, 7, 8, 10, 11, 12, 13, 15, 20])
    b, k = -2 * h, h * h - n
    if k == 0:
        return None
    S = lambda h_, n_, s="+": f"${h_} {s} {surd(n_)}$"  # noqa: E731
    disc = b * b - 4 * k
    s = r.choice(["+", "-"])
    return Q(f"${poly([1, b, k])} = 0$\n\nWhich of the following is a solution to the given equation?", S(h, n, s), S(F(-b, 2), disc // 4, s),
             wrong=[(S(-h, n, s), "Has the wrong sign on the first term. The formula starts with $-b$."), (S(-b, disc, s) if isqrt(disc) ** 2 != disc else None, "Does not divide by 2."), (S(h, disc, s), "Divides the first term by 2, but not the radical."), (S(h, h * h + abs(k), s) if isqrt(h * h + abs(k)) ** 2 != h * h + abs(k) and h * h + abs(k) != n else None, "Has a sign error under the radical."), (S(-b, n, s), "Divides the radical by 2, but not the first term.")],
             step=f"Complete the square: $(x {signed(-h)})^2 = {n}$.", trap="In the quadratic formula, the 2 divides both parts of the top.", full=f"$x {signed(-h)} = \\pm {surd(n)}$, so $x = {h} \\pm {surd(n)}$.", how="Completed the square, then used the quadratic formula.")


@sat(f"{ADV}.nonlinear_equations", 2, "use the discriminant to count solutions")
def how_many_solutions(r):
    a, b, c_ = r.randrange(1, 5), r.choice([-1, 1]) * r.randrange(2, 13), r.randrange(1, 16)
    want = r.choice([0, 1, 2])
    if want == 1:
        t = r.randrange(1, 7)
        a, b, c_ = 1, 2 * t * r.choice([-1, 1]), t * t
        a, b, c_ = (a * 2, b * 2, c_ * 2) if r.random() < .5 else (a, b, c_)
    d = b * b - 4 * a * c_
    n = 0 if d < 0 else 1 if d == 0 else 2
    if n != want:
        return None
    low = F(c_) - F(b * b, 4 * a)
    T = {0: "Zero", 1: "Exactly one", 2: "Exactly two", 9: "Infinitely many"}
    why = {0: "This needs a negative discriminant.", 1: "This needs a discriminant of 0.", 2: "This needs a positive discriminant.", 9: "This happens only when both sides are the same expression."}
    return Q(f"${poly([a, b, c_])} = 0$\n\nHow many distinct real solutions does the given equation have?", T[n], T[0 if low > 0 else 1 if low == 0 else 2], keep=True, wrong=[(T[i], why[i]) for i in (2, 1, 0, 9)],
             step=f"The discriminant is $b^2 - 4ac = {b * b} - {4 * a * c_} = {d}$.", trap="You do not need the solutions, only the sign of the discriminant.", full=f"The discriminant is {'negative, so there are no real solutions' if n == 0 else '0, so there is exactly one real solution' if n == 1 else 'positive, so there are two real solutions'}.", how="Used the discriminant, then the height of the lowest point of the parabola.")


@sat(f"{ADV}.nonlinear_equations", 3, "clear a fraction, then check the solution")
def solve_with_a_fraction(r):
    a, x0, x1 = r.randrange(1, 6), r.randrange(3, 12), -r.randrange(2, 9)
    # x + s = t/(x - a)?  (x - x0)(x - x1)=0 -> x^2 - (x0+x1)x + x0x1 = 0 ; write x(x - p) = q
    p, q = x0 + x1, -x0 * x1
    if p == 0 or x0 == -x1:
        return None
    return Q(f"${fr(q, 'x')} = x {signed(-p)}$\n\nWhat is the positive solution to the given equation?", x0, only(F(t) for t in range(1, 60) if F(q, t) == t - p), kind="number",
             step=f"Multiply both sides by $x$: ${q} = {poly([1, -p, 0])}$.", trap="Multiply every term on the right by $x$, not only the first.", full=f"${poly([1, -p, -q])} = 0$ factors as $(x - {x0})(x + {-x1}) = 0$. The positive solution is {x0}.", how="Solved the quadratic, then tried every whole number in the original equation.")


# ---- nonlinear functions ----
_GROW = [("the number of members of a club", "the club opened", "members", "members"), ("the number of deer in a park", "the study began", "deer", "deer"), ("the value, in dollars, of an account", "the account was opened", "dollars", "dollars")]


@sat(f"{ADV}.nonlinear_functions", 1, "the starting value of an exponential model")
def start_of_a_model(r):
    a, p = r.randrange(12, 90) * 25, r.choice([2, 3, 4, 5, 6, 8, 12, 15])
    what, when, unit, _ = r.choice(_GROW)
    b = F(100 + p, 100)
    W = (what[0].upper() + what[1:]).replace(" a ", " the ").replace(" an ", " the ")
    S = lambda t: f"{W} was {t} when {when}."  # noqa: E731
    f = lambda t: a * b**t  # noqa: E731
    return Q(f"$f(t) = {num(a)}({dec(b)})^t$\n\nThe function $f$ models {what} $t$ years after {when.replace('the study', 'a study')}. What is the best interpretation of {a:,} in this context?", S(f"{a:,}"), S(f"{int(f(0)):,}"),
             wrong=[(f"{W} increases by {a:,} each year.", f"The increase each year is {p}% of the current value."), (S(f"about {float(f(1)):,.0f}"), "This is the value after 1 year."), (f"{W} was {a:,} after {p} years.", f"{a:,} is the value when $t = 0$.")],
             step=f"Put in $t = 0$: any positive number to the power 0 is 1, so $f(0) = {num(a)}$.", trap="In a model like this, the number in front is the start, and the base gives the rate.", full=f"$t = 0$ is the moment {when}, and $f(0) = {num(a)}(1) = {num(a)}$.", how="Read the form of the function, then evaluated it at 0.")


@sat(f"{ADV}.nonlinear_functions", 2, "say what a value of a model means")
def value_in_words(r):
    a, p, n, y0 = r.randrange(12, 90) * 25, r.choice([2, 3, 4, 5, 6, 7]), r.randrange(4, 9), r.randrange(1990, 2016)
    b = F(100 + p, 100)
    v = f"{float(a * b**n):,.0f}"
    what, unit = r.choice([("the population of a village", "people"), ("the number of trees in an orchard", "trees"), ("the number of visitors to a garden each year", "visitors")])
    W = (what[0].upper() + what[1:]).replace(" a ", " the ").replace(" an ", " the ")
    key = f"{W} is estimated to be about {v} in {y0 + n}."
    return Q(f"The function $f(x) = {num(a)}({dec(b)})^x$ models {what}, where $x$ is the number of years after {y0}. Which of the following is the best interpretation of \"$f({n})$ is approximately equal to {v}\" in this context?", key, f"{W} is estimated to be about {float(a * sum([b**n])):,.0f} in {sum([y0] + [1] * n)}.",
             wrong=[(f"{W} is estimated to increase by about {v} every {n} years.", f"{v} is the whole value at that time, not the change."), (f"{W} is estimated to be about {n} times as great in {y0 + n} as in {y0}.", f"{n} is the number of years, not a multiplier."), (f"{W} is estimated to be about {n} greater in {y0 + n} than in {y0}.", f"{n} is the number of years, not a change in the value.")],
             step=f"The input, {n}, is the number of years after {y0}, and the output is the value of the model then.", trap="$f(x) = y$ pairs one time with one value. It does not describe a change.", full=f"{y0} + {n} = {y0 + n}, so the model estimates about {v} {unit} in {y0 + n}.", how="Matched the input and the output to the words that define them.")


@sat(f"{ADV}.nonlinear_functions", 2, "the vertex answers most and when")
def when_it_is_highest(r):
    a = r.choice([5, 16])
    t, h0 = r.randrange(2, 6 if a == 16 else 8), r.randrange(3, 60)
    b = 2 * a * t
    H = a * t * t + h0
    ask = r.random() < .5
    f = lambda x: -a * x * x + b * x + h0  # noqa: E731
    unit = "feet" if a == 16 else "meters"
    return Q(f"The function $h(t) = -{a}t^2 + {b}t + {h0}$ models the height, in {unit}, of a ball above the ground $t$ seconds after it is launched. According to the model, {'what is the maximum height, in ' + unit + ', of the ball' if ask else 'how many seconds after it is launched does the ball reach its maximum height'}?", H if ask else t, max(f(F(x, 2)) for x in range(0, 40)) if ask else max(range(0, 40), key=f), kind="number",
             step=f"The graph opens down, so the maximum is at the vertex, where $t = \\frac{{-b}}{{2a}} = \\frac{{{b}}}{{{2 * a}}} = {t}$.", trap=f"The constant {h0} is the height at launch, not the greatest height.", full=f"At $t = {t}$, the height is ${-a}({t * t}) + {b}({t}) + {h0} = {H}$ {unit}.", how="Used the vertex, then compared the heights at every half second.")


@sat(f"{ADV}.nonlinear_functions", 2, "build an exponential function from a table")
@act("math.functions.exponential_log", 2, "build an exponential function from a table")
def table_to_exponential(r):
    a, b = r.choice([2, 3, 4, 5, 6, 8, 12]), r.choice([2, 3, 4, F(1, 2)])
    if b == F(1, 2):
        a *= 8
    ys = [a * b**x for x in range(4)]
    if a == b or a == 1:
        return None
    f = lambda A, B: f"$f(x) = {num(A)}({num(B)})^x$"  # noqa: E731
    opts = [(f(a, b), lambda x: a * b**x, ""), (f(b, a), lambda x: b * F(a)**x, "Swaps the starting value and the multiplier."), (f"$f(x) = {lin(ys[1] - ys[0], a)}$", lambda x: (ys[1] - ys[0]) * x + a, "Fits the first two rows only. The change is not the same each time."), (f(ys[1], b), lambda x: ys[1] * b**x, "Uses the value at $x = 1$ as the starting value."), (f(a, 1 / F(b)), lambda x: a / F(b)**x, "Changes in the wrong direction.")]
    return Q("The table shows four values of $x$ and their corresponding values of $f(x)$. Which equation could define $f$?", f(a, b), only(t for t, g, _ in opts if all(g(x) == y for x, y in enumerate(ys))), wrong=[(t, w) for t, _, w in opts[1:]],
             figure={"kind": "table", "columns": ["x", *map(str, range(4))], "rows": [["f(x)", *[int(y) for y in ys]]]},
             step=f"Each value of $f(x)$ is {m(b)} times the one before, and $f(0) = {num(a)}$.", trap="Check a choice against more than one or two columns of the table.", full=f"A constant multiplier of {m(b)} and a start of {num(a)} give {f(a, b)}. For $x = 3$ that is {num(ys[3])}, as in the table.", how="Found the multiplier, then tested every choice in every column.")


@sat(f"{ADV}.nonlinear_functions", 3, "choose the form that shows a feature")
def form_that_shows(r):
    p, q = sorted(r.sample(range(1, 14), 2))
    if (p + q) % 2 or p + q == 0:
        return None
    a = r.choice([1, 2, 3])
    h = F(p + q, 2)
    k = a * (h - p) * (h - q)
    A = "" if a == 1 else str(a)
    forms = {"min": f"$f(x) = {A}(x - {num(h)})^2 {signed(k)}$", "zero": f"$f(x) = {A}(x - {p})(x - {q})$", "yint": f"$f(x) = {poly([a, -a * (p + q), a * p * q])}$", "none": f"$f(x) = {A}x(x - {p + q}) + {a * p * q}$"}
    ask = r.choice(["min", "zero"])
    txt = {"min": "the minimum value of $f$", "zero": "the $x$-coordinates of the $x$-intercepts of the graph of $y = f(x)$ in the $xy$-plane"}[ask]
    why = {"min": f"This form shows the minimum value, {m(k)}, not the $x$-intercepts.", "zero": f"This form shows the $x$-intercepts, {p} and {q}. The minimum value still has to be worked out.", "yint": f"This form shows the $y$-intercept, {a * p * q}.", "none": f"This form shows that $f(0)$ and $f({p + q})$ are both {a * p * q}."}
    shown = {"min": {h, k}, "zero": {F(p), F(q)}, "yint": {F(a * p * q)}, "none": {F(p + q), F(a * p * q)}}
    need = {"min": k, "zero": F(p)}[ask]
    if k in (h, p, q, -h):
        return None
    return Q(f"The four equations below all define the same quadratic function $f$. Which one displays {txt} as {'a constant or coefficient' if ask == 'min' else 'constants or coefficients'}?", forms[ask], forms[only(n for n, s in shown.items() if need in s)], wrong=[(forms[n], why[n]) for n in forms if n != ask],
             step=f"{'Vertex form, $a(x - h)^2 + k$, shows the minimum value, $k$.' if ask == 'min' else 'Factored form, $a(x - p)(x - q)$, shows the $x$-intercepts, $p$ and $q$.'}", trap="All four are correct equations for $f$. The question is which number you can read without more work.", full=f"The {'minimum value is ' + m(k) + ', at $x = ' + num(h) + '$' if ask == 'min' else f'graph crosses the $x$-axis at {p} and {q}'}. Only this form shows {'that number' if ask == 'min' else 'those numbers'}.", how="Found the feature, then checked which form has that number in it.")


@sat(f"{ADV}.nonlinear_functions", 4, "rewrite growth for a different length of time")
@act("math.functions.exponential_log", 4, "rewrite growth for a different length of time")
def growth_over_another_time(r):
    p, k, a = r.choice([10, 20, 30, 40, 50]), r.choice([2, 3]), r.randrange(8, 60) * 50
    b = F(100 + p, 100)
    yr = b**k
    per = {2: "6 months", 3: "4 months"}[k]
    f = lambda A, B, e="t": f"$P(t) = {num(A)}({dec(B)})^{{{e}}}$"  # noqa: E731
    step_by = F(a)
    for _ in range(k):
        step_by *= b
    what = r.choice(["bacteria in a pond sample", "followers of a band's page", "bees in a hive"])
    return Q(f"The number of {what} is {a:,} at the start of a study and increases by {p}% every {per}. Which function gives the number $t$ years after the start of the study?", f(a, yr), f(a, step_by / a),
             wrong=[(f(a, b), f"Uses the growth for {per} as the growth for a whole year."), (f(a, F(100 + k * p, 100)), f"Adds {p}% {'twice' if k == 2 else 'three times'}. Each increase also applies to the earlier increases."), (f(a, b, f"\\frac{{t}}{{{k}}}"), f"Has one increase every {k} years instead of {k} increases every year."), (f(a, b - 1), "Leaves out the 100% that is already there, so the number would go down.")],
             step=f"A year holds {k} periods of {per}, so in $t$ years there are ${k}t$ increases.", trap=f"Growth of {p}% {'twice' if k == 2 else 'three times'} a year is more than {k * p}% a year.", full=f"$P(t) = {num(a)}({dec(b)})^{{{k}t}}$, and $({dec(b)})^{k} = {dec(yr)}$, so $P(t) = {num(a)}({dec(yr)})^t$.", how="Rewrote the exponent, then grew one year step by step.")


@sat(f"{ADV}.nonlinear_functions", 4, "a parabola's symmetry gives a second point")
def same_height_twice(r):
    h, k, d = r.randrange(2, 8), r.randrange(-20, -2), r.randrange(1, 6)
    e = r.randrange(d + 1, d + 5)
    a = r.choice([1, 2, 3])
    x1, x2 = h - e, h + e
    y = a * e * e + k
    if x1 == 0 or h - d == 0 or y == k:
        return None
    b, c_ = -2 * a * h, a * h * h + k
    return Q(f"In the $xy$-plane, the graph of the quadratic function $f$ passes through the points $({x1}, {y})$, $({x2}, {y})$, and $({h}, {k})$. What is the value of $f({h + d})$?", a * d * d + k, a * (h + d) ** 2 + b * (h + d) + c_, kind="number",
             step=f"The first two points have the same height, so the vertex is halfway between them, at $x = {h}$.", trap="Once you see the vertex, there is no need for a system of three equations.", full=f"$f(x) = a(x - {h})^2 {signed(k)}$. The point $({x2}, {y})$ gives ${e * e}a {signed(k)} = {y}$, so $a = {a}$. Then $f({h + d}) = {'' if a == 1 else a}({d})^2 {signed(k)} = {a * d * d + k}$.", how="Used the vertex form, then the expanded form.")
