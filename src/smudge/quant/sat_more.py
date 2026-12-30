"""SAT Math templates: Problem-Solving and Data Analysis, Geometry and Trigonometry."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial

from smudge.quant.kit import TRIPLES, Q, dec, fr, lin, m, num, only, signed, template

sat = partial(template, "sat")
DATA, GEO = "math.problem_solving_data", "math.geometry_trig"


@sat(f"{DATA}.ratios_rates", 1, "convert units one step at a time")
def convert_the_rate(r):
    per_min, mins = r.choice([12, 15, 18, 24, 30, 36, 45, 50]), r.choice([60, 60, 1440])
    big, small, unit = r.choice([(4, "quarts", "gallons"), (16, "ounces", "pounds"), (12, "inches", "feet"), (3, "feet", "yards")])
    key = F(per_min * mins, big)
    slow = sum(F(per_min, big) for _ in range(mins))
    if key.denominator != 1:
        return None
    line = {"quarts": "A pump moves water", "ounces": "A machine fills bags with flour", "inches": "A belt moves", "feet": "A cable is wound"}[small]
    return Q(f"{line} at a constant rate of {per_min} {small} per minute. What is this rate, in {unit} per {'hour' if mins == 60 else 'day'}? (1 {unit[:-1] if unit != 'feet' else 'foot'} = {big} {small})", key, slow, kind="number",
             step=f"Multiply by {mins:,} minutes, then divide by {big} {small}.", trap=f"Going from {small} to {unit} makes the number smaller, so divide by {big}.", full=f"{per_min} × {mins:,} = {per_min * mins:,} {small}, and {per_min * mins:,} ÷ {big} = {num(key).replace('{,}', ',')} {unit}.", how="Converted the units, then checked by adding up every minute.")


@sat(f"{DATA}.percentages", 2, "percent change in two steps")
def after_two_changes(r):
    a, b = r.choice([10, 15, 20, 25, 30, 40]), r.choice([5, 10, 15, 20, 25, 30])
    up = r.random() < .5
    k = F(100 - a, 100) * F(100 + b if up else 100 - b, 100)
    p = F(1000) * (100 - a) / 100
    p += p * (b if up else -b) / 100
    thing = r.choice(["a tablet", "a winter coat", "a bicycle", "a set of dishes"])
    return Q(f"The price of {thing} was first reduced by {a}%. The reduced price was then {'raised' if up else 'reduced'} by {b}%. The final price is $p$% of the original price. What is the value of $p$?", k * 100, p / 10, kind="number",
             step=f"Multiply the factors: {dec(F(100 - a, 100))} × {dec(F(100 + b if up else 100 - b, 100))}.", trap=f"The second change is {b}% of the reduced price, so you cannot just {'add' if up else 'subtract'} {b}.", full=f"Start with 100. After the first change it is {100 - a}. {b}% of {100 - a} is {dec(F((100 - a) * b, 100))}, so the final price is {dec(k * 100)}.", how="Multiplied the factors, then checked with a price of 1,000.")


@sat(f"{DATA}.probability", 2, "choose the right total")
def from_a_table(r):
    n = [[r.randrange(8, 60) for _ in range(3)] for _ in range(2)]
    rows, cols, who = r.choice([(["Freshman", "Senior"], ["Bus", "Car", "Walk"], "how a group of students get to school"), (["Morning", "Evening"], ["Tea", "Coffee", "Juice"], "the drinks a café served in one day"), (["Adult", "Child"], ["Train", "Ferry", "Taxi"], "how visitors reached an island")])
    i, j = r.randrange(2), r.randrange(3)
    tot, rt, ct = sum(map(sum, n)), sum(n[i]), n[0][j] + n[1][j]
    by_row = r.random() < .5
    d = rt if by_row else ct
    noun = {"Freshman": "student", "Morning": "drink", "Adult": "visitor"}[rows[0]]
    listed = [(a, b) for a in range(2) for b in range(3) for _ in range(n[a][b])]
    pool = [t for t in listed if (t[0] == i if by_row else t[1] == j)]
    raw = lambda t, b: f"$\\frac{{{t}}}{{{b}}}$"  # noqa: E731
    lab = {"student": (f"is a {rows[i].lower()}", f"uses this way to get to school: {cols[j].lower()}"), "drink": (f"was served in the {rows[i].lower()}", f"was {cols[j].lower()}"), "visitor": (f"is {'an adult' if i == 0 else 'a child'}", f"came by {cols[j].lower()}")}[noun]
    given, want = lab if by_row else lab[::-1]
    return Q(f"The table summarizes {who}. If one {noun} who {given} is chosen at random, what is the probability that this {noun} {want}?".replace("drink who", "drink that"), raw(n[i][j], d), raw(sum(t == (i, j) for t in pool), len(pool)),
             wrong=[(raw(n[i][j], tot), "Divides by everyone in the table. Only those who fit the first condition count."), (raw(n[i][j], ct if by_row else rt), "Divides by the wrong total. It answers the question the other way around."), (raw(d, tot), "The chance of the first condition, not the second."), (raw(d - n[i][j], d), "The chance that it does not happen."), (raw(ct if by_row else rt, tot), "Ignores the condition.")],
             figure={"kind": "table", "columns": ["", *cols, "Total"], "rows": [*[[rows[a], *n[a], sum(n[a])] for a in range(2)], ["Total", *[n[0][b] + n[1][b] for b in range(3)], tot]]},
             step=f"The {noun} is chosen from one {'row' if by_row else 'column'} only, so the bottom number is {d}.", trap="\"If one who…\" shrinks the group. Do not divide by the grand total.", full=f"There are {d} in that group, and {n[i][j]} of them fit. The probability is {raw(n[i][j], d)}.", how="Read the table, then checked by listing everyone in the group.")


@sat(f"{DATA}.one_variable_data", 2, "what an extreme value does")
def add_an_outlier(r):
    xs = sorted(r.sample(range(20, 45), 7))
    big = r.random() < .6
    y = xs[-1] + r.randrange(40, 90) if big else r.randrange(1, 6)
    s = sorted([*xs, y])
    med0, med1, mean0, mean1 = F(xs[3]), F(s[3] + s[4], 2), F(sum(xs), 7), F(sum(s), 8)
    dmean, dmed = abs(mean1 - mean0), abs(med1 - med0)
    if dmean <= dmed:
        return None
    w = "increase" if big else "decrease"
    T = [f"The mean will {w} more than the median will.", f"The median will {w} more than the mean will.", "The mean and the median will change by the same amount.", "Neither the mean nor the median will change."]
    verdict = T[0] if dmean > dmed else T[1]
    thing = r.choice(["scores", "ages, in years, of the members of a choir", "times, in minutes, for a set of errands"])
    return Q(f"A data set of seven {thing} is {', '.join(map(str, xs))}. The value {y} is added to the data set. Which statement best describes the effect on the mean and the median?", T[0], verdict,
             wrong=[(T[1], "The median moves only to a neighboring value."), (T[2], f"The mean moves by about {float(dmean):.1f} and the median by {dec(dmed)}."), (T[3], "Both change, one far more than the other.")],
             step=f"{y} is far from the rest, and the mean uses its full size. The median only shifts one place.", trap="The median does change a little here, because the middle moves between two values.", full=f"The mean goes from about {float(mean0):.1f} to {float(mean1):.1f}. The median goes from {med0} to {dec(med1)}.", how="Reasoned from the extreme value, then checked by computing both exactly.")


@sat(f"{DATA}.two_variable_data", 2, "read a line of best fit")
def predicted_and_actual(r):
    k, b = r.choice([2, 3, 4, 5]), r.randrange(5, 30, 5)
    xs = list(range(1, 9))
    off = [r.choice([-4, -3, -2, 2, 3, 4]) for _ in xs]
    ys = [k * x + b + d for x, d in zip(xs, off)]
    i = r.randrange(8)
    what, unit, xn = r.choice([("The height of a seedling", "centimeters", "weeks"), ("The length of a queue", "people", "hours after opening"), ("The savings in a jar", "dollars", "months")])
    over = off[i] > 0
    return Q(f"The scatterplot shows {what[0].lower() + what[1:]}, in {unit}, at eight times, along with the line of best fit $y = {lin(k, b)}$. At $x = {xs[i]}$, how much {'greater' if over else 'less'}, in {unit}, is the actual value than the value the line predicts?", abs(off[i]), abs(ys[i] - sum([k] * xs[i], b)), ok=lambda v: v > 0,
             wrong=[(ys[i], "The actual value itself."), (k * xs[i] + b, "The predicted value itself."), (k, "The slope of the line."), (abs(off[i]) + 1, "Misreads the scale by 1."), (abs(off[(i + 1) % 8]) if abs(off[(i + 1) % 8]) != abs(off[i]) else None, "Reads the gap at the next point."), (abs(off[i]) + k, "Reads the line one step over."), (b, "The $y$-intercept of the line.")],
             figure={"kind": "plot", "functions": [{"expr": f"{k}*x + {b}"}], "points": [{"x": x, "y": y} for x, y in zip(xs, ys)], "x": {"min": 0, "max": 9, "step": 1, "label": xn.capitalize()}, "y": {"min": 0, "max": (max(ys) // 10 + 1) * 10, "step": 5, "label": unit.capitalize()}},
             step=f"The line predicts {k}({xs[i]}) + {b} = {k * xs[i] + b}.", trap="Compare the point with the line at the same $x$. Do not compare it with the point beside it.", full=f"The point at $x = {xs[i]}$ is at {ys[i]}, and the line is at {k * xs[i] + b}. The difference is {abs(off[i])}.", how="Subtracted the prediction, then checked against the data behind the plot.")


@sat(f"{DATA}.inference", 2, "margin of error")
def margin_of_error(r):
    p, e, n = r.randrange(22, 78), r.randrange(2, 7), r.choice([200, 300, 400, 500, 650, 800])
    place, plan = r.choice([("the city's registered voters", "favor a new library"), ("the households in a county", "own a pet"), ("the students at a university", "prefer morning classes")])
    lo, hi = p - e, p + e
    asked, place = place, place.replace(" a ", " the ")
    good = f"It is plausible that between {lo}% and {hi}% of {place} {plan}."
    rows = [(good, ""), (f"Exactly {p}% of {place} {plan}.", "A sample gives an estimate, not an exact value."), (f"At most {lo}% of {place} {plan}.", "The interval has a top end as well."), (f"Between {lo}% and {hi}% of the people in the sample {plan}.", f"In the sample it is {p}% exactly. The interval is about everyone."), (f"The poll was wrong for {e}% of the people asked.", "A margin of error is not a share of wrong answers.")]
    return Q(f"A random sample of {n} was drawn from {asked}. In the sample, {p}% {plan}, and the margin of error for this estimate is {e} percentage points. Which conclusion is best supported?", good, f"It is plausible that between {min(p - e, p + e)}% and {max(p - e, p + e)}% of {place} {plan}.", wrong=rows[1:],
             step=f"Go {e} below and {e} above {p}%.", trap="The margin of error describes the whole population, not the people who were asked.", full=f"The interval is {p} − {e} = {lo} to {p} + {e} = {hi} percent. It gives plausible values for the whole group the random sample came from.", how="Built the interval, then checked its ends.")


@sat(f"{DATA}.inference", 1, "scale a sample up")
def scale_the_sample(r):
    n, k = r.choice([40, 50, 60, 80, 120, 150]), r.choice([20, 25, 30, 40, 50])
    hit = r.randrange(6, n // 2)
    N = n * k
    what = r.choice([("light bulbs", "were cracked", "a shipment"), ("seeds", "did not sprout", "a sack"), ("apples", "were bruised", "a delivery")])
    return Q(f"An inspector chose {n} {what[0]} at random from {what[2]} of {N:,}, and {hit} of them {what[1]}. Based on this sample, about how many of the {N:,} {what[0]} would be expected to have the same problem?", F(hit * N, n), sum(hit for _ in range(N // n)), kind="number",
             step=f"The sample share is $\\frac{{{hit}}}{{{n}}}$. Take that share of {N:,}.", trap=f"Do not multiply {hit} by {n}. Find how many samples of {n} fit in {N:,}.", full=f"{N:,} ÷ {n} = {k}, so expect {hit} × {k} = {hit * k:,}.", how="Scaled the share, then checked by adding equal samples.")


@sat(f"{DATA}.one_variable_data", 2, "averages from a frequency table")
def mean_from_frequencies(r):
    vals, fs = list(range(1, 6)), [r.randrange(1, 9) for _ in range(5)]
    n, t = sum(fs), sum(v * f for v, f in zip(vals, fs))
    key = F(t, n)
    if key.denominator not in (1, 2, 4, 5) or key == 3:
        return None
    flat = [v for v, f in zip(vals, fs) for _ in range(f)]
    mode = max(vals, key=lambda v: fs[v - 1])
    q = r.choice([("Number of pets", "Number of families"), ("Goals scored", "Number of games"), ("Books read", "Number of members")])
    return Q("The frequency table summarizes a data set. What is the mean of the data set?", key, F(sum(flat), len(flat)), show=dec, kind="number" if r.random() < .5 else "one",
             wrong=[(F(3), "Averages the five values and ignores how often each occurs."), (F(n, 5), "Averages the frequencies."), (F(flat[n // 2]), "The median."), (F(mode), "The most common value."), (F(t, 5), "Divides by the number of rows, not the number of data values."), (key + F(1, 2), "An arithmetic slip."), (key - F(1, 2), "An arithmetic slip.")],
             figure={"kind": "table", "columns": [q[0], q[1]], "rows": [[v, f] for v, f in zip(vals, fs)]}, step=f"Multiply each value by its frequency and add: {t}. Then divide by {n}.", trap=f"There are {n} data values, not 5.", full=" + ".join(f"{v}×{f}" for v, f in zip(vals, fs)) + f" = {t}. There are {n} values, so the mean is {t} ÷ {n} = {dec(key)}.", how="Weighted by frequency, then checked by writing out the whole list.")


# ---- geometry and trigonometry ----
@sat(f"{GEO}.circles", 3, "complete the square twice")
def circle_from_equation(r):
    h, k, rad = r.choice([x for x in range(-9, 10) if x]), r.choice([x for x in range(-9, 10) if x]), r.randrange(2, 13)
    c_ = rad * rad - h * h - k * k
    if c_ == 0 or abs(h) == rad:
        return None
    on = [(x, k) for x in range(-40, 41) if x * x + k * k - 2 * h * x - 2 * k * k == c_]
    diam = r.random() < .35
    return Q(f"$x^2 + y^2 {signed(-2 * h)}x {signed(-2 * k)}y = {num(c_)}$\n\nThe graph of the given equation in the $xy$-plane is a circle. What is the length of its {'diameter' if diam else 'radius'}?", (2 if diam else 1) * rad, F(on[-1][0] - on[0][0], 1 if diam else 2), kind="number" if r.random() < .5 else "one",
             wrong=[(rad * rad, "The square of the radius."), (2 * rad if not diam else rad, "The diameter." if not diam else "The radius."), (abs(c_), "The number on the right before completing the square."), (abs(h) + abs(k), "Adds the coordinates of the center."), (h * h + k * k, "The amount added to both sides."), (rad + 1, "An arithmetic slip of 1."), (2 * rad + 2, "An arithmetic slip."), (abs(2 * h), "The coefficient of $x$.")],
             step=f"Complete both squares: $({lin(1, -h)})^2 + ({lin(1, -k, 'y')})^2 = {rad * rad}$.", trap="The right side is the radius squared, so take the square root.", full=f"Add {h * h} and {k * k} to both sides: ${num(c_)} + {h * h} + {k * k} = {rad * rad}$. The radius is {rad}" + (f" and the diameter is {2 * rad}." if diam else "."), how="Completed the squares, then checked by finding the two ends of a diameter.")


@sat(f"{GEO}.lines_angles_triangles", 2, "similar triangles")
def parallel_cut(r):
    a, b, k = r.randrange(3, 10), r.randrange(3, 12), r.choice([F(3, 2), F(2), F(5, 2), F(3), F(4, 3), F(5, 3)])
    big, base = a * k, b * k
    if big.denominator > 1 or base.denominator > 1 or a == b:
        return None
    ask_rest = r.random() < .5
    # AD = a, AB = big, DE = b, BC = base
    key = base if not ask_rest else big - a
    chk = b + b * (big - a) / a if not ask_rest else F(a * (base - b), b)
    fig = {"kind": "geometry", "points": {"A": [3, 6], "B": [0, 0], "C": [8, 0], "D": {"on": ["A", "B"], "at": round(float(1 / k), 4)}, "E": {"on": ["A", "C"], "at": round(float(1 / k), 4)}}, "polygons": [{"points": ["A", "B", "C"]}], "segments": [{"ends": ["D", "E"], "arrows": 1}, {"ends": ["B", "C"], "arrows": 1}], "to_scale": False}
    given = f"$AD = {a}$, $AB = {num(big)}$, and $DE = {b}$" if not ask_rest else f"$AD = {a}$, $DE = {b}$, and $BC = {num(base)}$"
    return Q(f"In the figure, $\\overline{{DE}}$ is parallel to $\\overline{{BC}}$, {given}. What is the length of $\\overline{{{'BC' if not ask_rest else 'DB'}}}$?", key, chk, figure=fig, kind="number" if r.random() < .4 else "one",
             wrong=[(big, "The length of $\\overline{AB}$."), (b + big - a, "Adds the same length to both. Similar triangles scale; they do not shift."), (F(b * big, big - a), "Compares with $\\overline{DB}$ instead of the whole side."), (F(a * a, b), "Sets up the ratio upside down."), (big - a, "The length of $\\overline{DB}$."), (F(big - a) * b / a, "Finds only the extra part."), (base, "The length of $\\overline{BC}$."), (key + 1, "An arithmetic slip of 1."), (base - b, "Subtracts the two parallel sides.")],
             step=f"Triangles $ADE$ and $ABC$ are similar, with a scale factor of {m(k)}.", trap="Compare whole side with whole side: $AD$ to $AB$, not $AD$ to $DB$.", full=(f"$\\frac{{AB}}{{AD}} = {num(k)}$, so $BC = {b} \\times {num(k)} = {num(base)}$." if not ask_rest else f"$\\frac{{BC}}{{DE}} = {num(k)}$, so $AB = {a} \\times {num(k)} = {num(big)}$, and $DB = {num(big)} - {a} = {num(big - a)}$."), how="Used the scale factor, then checked with the ratio of the parts.")


@sat(f"{GEO}.right_triangles_trig", 3, "sine and cosine of complements")
def complement_rule(r):
    a, b, q, p = r.randrange(2, 7), r.randrange(-20, 21), r.randrange(2, 7), r.randrange(-20, 31)
    x = F(90 - b - p, a + q)
    if x.denominator != 1 or not 4 < x < 30 or not b or not p or not 0 < a * x + b < 90 or a == q:
        return None
    return Q(f"In the equation $\\sin({lin(a, b)})° = \\cos({lin(q, p)})°$, both angles are acute. What is the value of $x$?", x, only(t for t in range(1, 90) if 0 < a * t + b < 90 and 0 < q * t + p < 90 and a * t + b == 90 - (q * t + p)), kind="number" if r.random() < .4 else "one", ok=lambda v: F(v).denominator == 1,
             wrong=[(F(b - p, q - a), "Sets the angles equal. Sine and cosine match when the angles add to 90°."), (F(180 - b - p, a + q), "Makes the angles add to 180°."), (a * x + b, "The first angle, not $x$."), (q * x + p, "The second angle, not $x$."), (x + 2, "An arithmetic slip."), (x - 2, "An arithmetic slip."), (x + 5, "An arithmetic slip."), (90 - x, "The complement of $x$.")],
             step=f"The angles must add to 90: $({lin(a, b)}) + ({lin(q, p)}) = 90$.", trap="Equal sine and cosine does not mean equal angles, except at 45°.", full=f"${lin(a + q, b + p)} = 90$, so $x = {num(x)}$. The angles are {num(a * x + b)}° and {num(q * x + p)}°, which add to 90°.", how="Solved the angle sum, then checked every whole number of degrees.")


@sat(f"{GEO}.right_triangles_trig", 2, "sides to a trig ratio")
def ratio_from_sides(r):
    a, b, h = r.choice(TRIPLES)
    if r.random() < .5:
        a, b = b, a
    fn, given = r.choice(["sin", "cos", "tan"]), r.choice(["legs", "hyp"])
    # right angle at C, BC = a is opposite A, AC = b
    val = {"sin": F(a, h), "cos": F(b, h), "tan": F(a, b)}[fn]
    s2 = {"sin": 1 - F(b, h) ** 2, "cos": 1 - F(a, h) ** 2, "tan": F(a * a, h * h - a * a)}[fn]
    chk = only(F(n, d) for n in {a, b} for d in {b, h, a} if F(n, d) ** 2 == s2 and n != d)
    fig = {"kind": "geometry", "points": {"C": [0, 0], "A": [b, 0], "B": [0, a]}, "polygons": [{"points": ["A", "B", "C"]}], "segments": [{"ends": ["C", "B"], "label": str(a)}, {"ends": ["A", "C"], "label": str(b)} if given == "legs" else {"ends": ["A", "B"], "label": str(h)}], "angles": [{"at": "C", "from": "A", "to": "B", "right": True}]}
    return Q(f"In the right triangle shown, what is the value of $\\{fn} A$?", val, chk, figure=fig, kind="number" if r.random() < .4 else "one", shuffle=True, show=m,
             wrong=[(F(a, h), "This is $\\sin A$."), (F(b, h), "This is $\\cos A$."), (F(a, b), "This is $\\tan A$."), (F(b, a), "Upside down: adjacent over opposite."), (F(h, a), "Hypotenuse over opposite."), (F(h, b), "Hypotenuse over adjacent.")],
             step=f"From angle $A$, the opposite side is {a}, the adjacent side is {b} and the hypotenuse is {h}.", trap="Name the sides from angle $A$. Opposite and adjacent switch if you use angle $B$.", full=f"The missing side comes from ${a}^2 + {b}^2 = {h}^2$. " + {"sin": "Sine is opposite over hypotenuse", "cos": "Cosine is adjacent over hypotenuse", "tan": "Tangent is opposite over adjacent"}[fn] + f": ${num(val)}$.", how="Read the ratio from the sides, then checked with sin² + cos² = 1.")


@sat(f"{GEO}.area_volume", 2, "volume formulas")
def cone_and_cylinder(r):
    rad, h = r.randrange(2, 13), r.randrange(3, 19, 3)
    cone = r.random() < .6
    v = F(rad * rad * h, 3 if cone else 1)
    diam = r.random() < .5
    slow = F(2 * rad, 2) ** 2 * h / (3 if cone else 1)
    pi = lambda x: f"${num(x)}\\pi$"  # noqa: E731
    return Q(f"A right circular {'cone' if cone else 'cylinder'} has a height of {h} centimeters and a base with a {'diameter' if diam else 'radius'} of {2 * rad if diam else rad} centimeters. What is its volume, in cubic centimeters?", v, slow, show=pi, ok=lambda x: F(x).denominator == 1,
             wrong=[(v * 3 if cone else F(v, 3), "Forgets the $\\frac{1}{3}$ in the cone formula." if cone else "Uses the cone formula."), (v * 4 if diam else F(v, 4), "Uses the diameter as the radius." if diam else "Halves the radius first."), (F(rad * h, 3 if cone else 1), "Does not square the radius."), (F(2 * rad * h), "Uses the formula for the side area."), (F(rad * h * h, 3 if cone else 1), "Squares the height instead of the radius."), (v * 2, "Doubles the volume."), (F(rad * rad), "The area of the base.")],
             step=f"$V = {fr(1, 3) if cone else ''}\\pi r^2 h$ with $r = {rad}$ and $h = {h}$.", trap="The formula needs the radius. Halve the diameter first." if diam else "Square the radius before you multiply by the height.", full=f"${fr(1, 3) if cone else ''}\\pi \\times {rad}^2 \\times {h} = {num(v)}\\pi$.", how="Used the volume formula, then checked starting from the diameter.")


@sat(f"{GEO}.area_volume", 3, "lengths, areas and volumes scale differently")
def scale_factor_powers(r):
    k, deep = r.choice([F(2), F(3), F(4), F(5), F(3, 2), F(5, 2), F(1, 2)]), r.random() < .5
    base = r.choice([8, 12, 16, 20, 24, 32, 40, 48, 64, 80])
    e = 3 if deep else 2
    key = base * k**e
    if key.denominator != 1:
        return None
    side, side2 = F(6), F(6) * k
    return Q((f"Two similar rectangular prisms have heights of {num(side)} inches and {num(side2)} inches. The volume of the first is {base} cubic inches. What is the volume of the second, in cubic inches?" if deep else f"Triangle $ABC$ is similar to triangle $DEF$. A side of $ABC$ is {num(side)} inches long, and the matching side of $DEF$ is {num(side2)} inches long. The area of $ABC$ is {base} square inches. What is the area of $DEF$, in square inches?"), key, side2**e * base / side**e, kind="number" if r.random() < .4 else "one",
             wrong=[(base * k, "Scales by the length ratio only."), (base * k**2 if deep else base * k**3, "Uses the rule for area." if deep else "Uses the rule for volume."), (F(base), "Assumes nothing changes."), (F(base) / k**e, "Scales the wrong way."), (base + side2 - side, "Adds the difference in length."), (base * k * 2, "Doubles instead of squaring."), (base * k**e + base, "Adds the first one in as well.")],
             step=f"The scale factor is {m(k)}, so {'volume' if deep else 'area'} scales by {m(k)}{'³' if deep else '²'} = {m(k**e)}.", trap=f"{'Volume has three' if deep else 'Area has two'} dimensions, and each one is scaled.", full=f"{base} × {m(k**e)} = {num(key)}.", how="Scaled by the power of the ratio, then checked by comparing full measurements.")


@sat(f"{GEO}.lines_angles_triangles", 1, "exterior angle of a triangle")
def outside_angle(r):
    p, q = r.randrange(30, 85), r.randrange(30, 85)
    if p == q or p + q > 150:
        return None
    third, ext = 180 - p - q, p + q
    ask = r.random() < .5
    fig = {"kind": "geometry", "points": {"P": [0, 0], "Q": [6, 0], "R": {"angles": {"P": p, "Q": third}, "side": "left"}, "S": [8.5, 0]}, "segments": [["P", "S"], ["P", "R"], ["Q", "R"]], "angles": [{"at": "P", "from": "Q", "to": "R", "label": f"{p}°"}] + ([{"at": "R", "from": "P", "to": "Q", "label": f"{q}°"}, {"at": "Q", "from": "S", "to": "R", "label": "x°"}] if ask else [{"at": "Q", "from": "S", "to": "R", "label": f"{ext}°"}, {"at": "R", "from": "P", "to": "Q", "label": "x°"}])}
    return Q("In the figure, $Q$ lies on $\\overline{PS}$. What is the value of $x$?", ext if ask else q, 180 - third if ask else 180 - p - (180 - ext), figure=fig, kind="number" if r.random() < .4 else "one",
             wrong=[(third, "The angle inside the triangle at $Q$."), (180 - p if ask else 180 - ext, "Subtracts one angle from 180°."), (180 - q if ask else ext, "Subtracts the wrong angle from 180°." if ask else "The outside angle itself."), (p, "The angle at $P$."), (abs(p - q), "Subtracts the two angles."), (q if ask else 180 - p, "The angle at $R$." if ask else "Subtracts one angle from 180°."), (90, "Assumes a right angle."), (ext + p if not ask else 360 - ext, "Adds in place of subtracting." if not ask else "Subtracts from 360°.")],
             step="An outside angle of a triangle equals the sum of the two inside angles that are not next to it.", trap="Do not mix up the angle inside the triangle at $Q$ with the one outside it.", full=(f"$x = {p} + {q} = {ext}$." if ask else f"${p} + x = {ext}$, so $x = {q}$.") + f" The angle inside at $Q$ is {third}°, and {third} + {ext} = 180.", how="Used the outside angle rule, then checked with the 180° in the triangle.")
