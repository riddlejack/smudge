"""GRE Quantitative Reasoning templates: geometry and data analysis, with figures and charts."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import combinations, permutations
from math import comb

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, pct, plural, qc, relate, root, surd, template, usd, TRIPLES

gre = partial(template, "gre")
GEO, DATA = "quant.geometry", "quant.data_analysis"


# ---- geometry ----
@gre(f"{GEO}.triangles", 2, "triangle inequality")
def possible_perimeter(r):
    a, b = r.randrange(4, 14), r.randrange(6, 20)
    if a == b:
        return None
    lo, hi = abs(a - b) + a + b, 2 * (a + b)
    vals = sorted({lo, lo + 1, hi - 1, hi, r.randrange(lo + 2, hi - 1), hi + 2, a + b})
    good = [v for v in vals if lo < v < hi]
    sides = {a + b + x for x in range(1, 80) if a + b > x and a + x > b and b + x > a}
    return Q(f"Two sides of a triangle have lengths {a} and {b}, and the length of the third side is an integer. Which of the following could be the perimeter of the triangle?\n\nIndicate all such perimeters.", good, [v for v in vals if v in sides], kind="many",
             options=[(v, v in good, f"The third side would be {v - a - b}, " + ("which fits." if v in good else "which is not a length." if v <= a + b else f"but it must be more than {abs(a - b)} and less than {a + b}.")) for v in vals],
             step=f"The third side is more than {b} − {a} = {b - a} and less than {a + b}." if b > a else f"The third side is more than {a} − {b} = {a - b} and less than {a + b}.", trap="The ends are not allowed. At either end the three sides lie flat in a line.",
             full=f"The third side runs from {abs(a - b) + 1} to {a + b - 1}, so the perimeter runs from {lo + 1} to {hi - 1}. The perimeters in that range are {', '.join(map(str, good))}.",
             how="Used the triangle inequality, then checked every whole-number third side.")


@gre(f"{GEO}.circles", 3, "subtract areas")
def square_and_circle(r):
    s, inside = r.choice(range(4, 42, 2)), r.random() < .5
    h = s // 2
    # inside: circle in the square, shade the corners. Else: square in the circle, shade the four slices.
    key = (s * s, -h * h) if inside else (-s * s, F(s * s, 2))
    quarter = (h * h, -F(h * h, 4)) if inside else (-F(s * s, 4), F(s * s, 8))
    show = lambda v: "$" + (f"{num(v[0])} - {num(-v[1]) if v[1] != -1 else ''}\\pi" if v[0] > 0 else f"{num(v[1]) if v[1] != 1 else ''}\\pi - {num(-v[0])}") + "$"  # noqa: E731
    pts = {"O": [h, h], "A": [0, 0], "B": [s, 0], "C": [s, s], "D": [0, s]}
    fig = {"kind": "geometry", "points": pts, "circles": [{"center": "O", "radius": h} if inside else {"center": "O", "through": "A"}], "polygons": [{"points": ["A", "B", "C", "D"]}],
           "segments": [{"ends": ["A", "B"], "label": str(s)}], "marks": [{"point": "O", "dot": True}] + [{"point": p, "label": False} for p in "ABCD"]}
    wrong = [((s * s, -F(s * s)), f"Uses the side, {s}, as the radius."), ((s * s, -s), "Uses the circumference in place of the area."), ((4 * s, -h * h), "Uses the perimeter of the square."), ((s * s, -F(h * h, 2)), "Takes away only half the circle."), ((s * s, -2 * h * h), "Doubles the area of the circle."), ((h * h, -F(h * h, 4)), "Finds one corner only.")] if inside else \
            [((-s * s, F(h * h)), "Uses half the side as the radius. The radius runs to a corner."), ((-s * s, F(s * s)), "Uses the side of the square as the radius."), ((-s * s, F(2 * s * s)), "Uses the diagonal as the radius."), ((-F(s * s, 4), F(s * s, 8)), "Finds one slice only."), ((-4 * s, F(s * s, 2)), "Uses the perimeter of the square."), ((-F(s * s, 2), F(s * s, 2)), "Takes away only half the square.")]
    where = f"The circle with center $O$ is inscribed in a square with side length {s}." if inside else f"A square with side length {s} is inscribed in the circle with center $O$."
    what = "inside the square but outside the circle" if inside else "inside the circle but outside the square"
    return Q(f"{where} What is the area of the region that is {what}?", key, tuple(4 * x for x in quarter), wrong=wrong, show=show, figure=fig,
             step=f"The radius is half the side, {h}." if inside else f"The diagonal of the square is a diameter: ${surd(s * s * 2)}$. So the radius squared is {s * s // 2}.", trap="The side of the square is the diameter, not the radius." if inside else "The radius goes to a corner of the square, not to the middle of a side.",
             full=(f"Square: {s} × {s} = {s * s}. Circle: $\\pi \\times {h}^2 = {h * h}\\pi$. " if inside else f"Circle: $\\pi r^2 = {s * s // 2}\\pi$. Square: {s} × {s} = {s * s}. ") + f"The difference is {show(key)}.",
             how="Subtracted the areas, then checked by adding four equal pieces.")


@gre(f"{GEO}.lines_angles", 2, "angles between parallel lines")
def parallel_lines(r):
    a, b = r.choice([2, 3, 4, 5]), r.choice([2, 3, 4, 5, 6])
    x = r.randrange(10, 34)
    same = r.random() < .5
    ang1 = r.randrange(50, 85) if same else r.randrange(48, 78)
    ang2 = 180 - ang1 if same else ang1
    p, q = ang1 - a * x, ang2 - b * x
    if a == b or not -40 <= p <= 60 or not -40 <= q <= 60 or p == 0 or q == 0 or ang1 == 90:
        return None
    sol = F(180 - p - q, a + b) if same else F(q - p, a - b)
    top, base = [3.2, 2.6], [0, 0]
    fig = {"kind": "geometry", "points": {"A": base, "B": {"from": "A", "dist": 3, "angle": ang1}, "C": [-2.4, 0], "D": [4, 0], "E": {"from": "B", "dist": 2.8, "angle": 180}, "F": {"from": "B", "dist": 3.4, "angle": 0}, "G": {"from": "A", "dist": 4, "angle": ang1}, "H": {"from": "A", "dist": 1, "angle": 180 + ang1}},
           "segments": [["C", "D"], ["E", "F"], ["H", "G"]], "labels": [{"at": [4.3, 0], "text": "k"}, {"at": [round(3.7 + 3 * _cos(ang1), 2), round(3 * _sin(ang1), 2)], "text": "ℓ"}],
           "angles": [{"at": "A", "from": "D", "to": "B", "label": f"({lin(a, p)})°"}, {"at": "B", "from": "F" if same else "E", "to": "A", "label": f"({lin(b, q)})°"}],
           "marks": [{"point": n, "label": False} for n in "ABCDEFGH"]}
    ask_big = r.random() < .4
    key, chk = (F(max(ang1, ang2)), max(a * sol + p, b * sol + q)) if ask_big and same else (F(x), sol)
    ask = "What is the measure, in degrees, of the larger of the two marked angles?" if ask_big and same else "What is the value of $x$?"
    wrong = [(F(q - p, a - b), "Sets the two angles equal. These two add to 180 degrees." if same else ""), (F(180 - p - q, a + b), "Adds the two angles to 180. These two are equal." if not same else ""), (F(90 - p - q, a + b), "Adds the two angles to 90."), (F(180 - p, a), "Sets one angle equal to 180."), (F(ang1), "The size of an angle, not $x$." if key == x else "The smaller angle."),
             (F(ang2), "The size of an angle, not $x$."), (F(x), "The value of $x$, not the angle."), (F(180 - ang1), "The angle next to it on the line."), (F(180 + p + q, a + b), "Loses a sign when collecting terms."), (F(360 - p - q, a + b), "Adds the two angles to 360.")]
    return Q(f"In the figure, lines $k$ and $\\ell$ are parallel. {ask}", key, chk, wrong=[w for w in wrong if w[1]], figure=fig, ok=lambda v: 4 < v < 180 and F(v).denominator == 1,
             step="The marked angles are on the same side between the parallel lines, so they add to 180°." if same else "The marked angles are on opposite sides between the parallel lines, so they are equal.",
             trap="Look at which side of the crossing line each angle is on. Same side means they add to 180°; opposite sides means they are equal.",
             full=(f"$({lin(a, p)}) + ({lin(b, q)}) = 180$ gives ${lin(a + b, p + q)} = 180$, so $x = {x}$." if same else f"${lin(a, p)} = {lin(b, q)}$ gives $x = {x}$.") + f" The angles are {ang1}°" + (f" and {ang2}°." if same else " each."),
             how="Solved the angle equation, then checked it against the angles in the drawing.")


def _cos(d):
    from math import cos, radians
    return cos(radians(d))


def _sin(d):
    from math import radians, sin
    return sin(radians(d))


@gre(f"{GEO}.triangles", 3, "what the angle does to the opposite side")
def angle_and_side(r):
    a, b, h = r.choice(TRIPLES)
    deg = r.choice([90, None, r.randrange(94, 130), r.randrange(50, 86)])
    key = {90: "C", None: "D"}.get(deg) or ("A" if deg > 90 else "B")
    given = f"In triangle $PQR$, $PQ = {a}$ and $QR = {b}$." + ("" if deg is None else f" The measure of angle $Q$ is {deg}°.")
    # Second method: put Q at the origin and compare squared lengths, with cos Q taken from the sign of the turn.
    cosines = [F(-9, 10), F(-1, 10), F(0), F(1, 10), F(9, 10)] if deg is None else [F(round(-_sin(deg - 90) * 10**6), 10**6)]
    pairs = [(a * a + b * b - 2 * a * b * k, h * h) for k in cosines]
    say = {"A": f"An angle over 90° stretches the opposite side beyond {h}.", "B": f"An angle under 90° keeps the opposite side shorter than {h}.", "C": f"A right angle gives exactly {h}.", "D": f"The angle at $Q$ is not given, so the opposite side can be shorter or longer than {h}."}
    return Q(qc(given, "$PR$", str(h)), key, relate(pairs), kind="qc",
             wrong=[("A", "This needs angle $Q$ to be greater than 90°."), ("B", "This needs angle $Q$ to be less than 90°."), ("C", "This needs angle $Q$ to be exactly 90°."), ("D", "Two sides and the angle between them fix the triangle, so $PR$ has one value.")],
             step=f"With a right angle at $Q$, $PR$ would be ${root(f'{a}^2 + {b}^2')} = {h}$. Compare the real angle with 90°.", trap=f"The numbers {a}, {b}, {h} look like a right triangle, but nothing says the angle is 90°." if deg != 90 else "Here the right angle is given, so the Pythagorean theorem applies.",
             full=f"The wider the angle at $Q$, the longer the side across from it. {say[key]}", how="Compared the angle with 90 degrees, then checked with the law of cosines.")


@gre("quant.algebra.coordinate", 2, "perpendicular slopes")
def perpendicular_through(r):
    p, q = r.choice([(1, 2), (2, 1), (3, 1), (1, 3), (2, 3), (3, 2), (3, 4), (4, 1)])
    neg = r.choice([1, -1])
    slope = F(neg * p, q)
    perp = -1 / slope
    x0 = p * r.choice([-3, -2, -1, 1, 2, 3])
    y0, c0 = r.randrange(-7, 9), r.randrange(-6, 7)
    key = y0 - perp * x0
    if key == 0 or not c0 or not y0:
        return None
    t = only(y for y in range(-300, 301) if (0 - x0) * q + (y - y0) * (neg * p) == 0)  # the two directions meet at a right angle
    return Q(f"Line $j$ has the equation $y = {num(slope) if abs(slope) != 1 else ''}x {'+' if c0 > 0 else '-'} {abs(c0)}$. Line $k$ is perpendicular to line $j$ and passes through the point $({num(x0)}, {num(y0)})$. What is the $y$-intercept of line $k$?", key, t,
             ok=lambda v: v != 0 and F(v).denominator < 5,
             wrong=[(y0 - slope * x0, "Uses the slope of line $j$, which gives a parallel line."), (y0 + perp * x0, "Loses a sign when solving for the intercept."), (y0 - x0 / slope, "Takes the reciprocal slope but forgets to change its sign."), (F(c0), "The intercept of line $j$."), (y0 + slope * x0, "Changes the sign of the slope but does not flip it."), (F(y0), "The $y$-coordinate of the point."), (-key, "Loses a sign."), (F(y0 + c0), "Adds the point's $y$-coordinate to the old intercept."), (key + 2, "Close, but no right step leads to it."), (key - 2, "Close, but no right step leads to it.")],
             step=f"The slope of line $k$ is ${num(perp)}$, the negative reciprocal of ${num(slope)}$.", trap="Flip the slope and change its sign. Doing only one of the two gives a different line.",
             full=f"Put the point into $y = {num(perp) if abs(perp) != 1 else ('-' if perp < 0 else '')}x + b$: ${num(y0)} = {num(perp * x0)} + b$, so $b = {num(key)}$.",
             how="Used the negative reciprocal, then checked that the two directions meet at a right angle.")


@gre("quant.geometry.solids", 3, "scale each dimension")
def resized_cylinder(r):
    up, down = r.choice([10, 20, 25, 30, 40, 50, 100]), r.choice([10, 20, 25, 30, 40, 50, 60])
    k = F(100 + up, 100) ** 2 * F(100 - down, 100)
    key = abs(k - 1) * 100
    if key == 0 or key.denominator > 2:
        return None
    rad, ht = F(20), F(200)
    before, rad2, ht2 = rad * rad * ht, rad + rad * up / 100, ht - ht * down / 100
    chk = (rad2 * rad2 * ht2 - before) * 100 / before
    word = "increase" if k > 1 else "decrease"
    other = lambda x: abs(x - 1) * 100  # noqa: E731
    return Q(f"The radius of a right circular cylinder is increased by {up} percent and its height is decreased by {down} percent. By what percent does the volume {word}?", key, abs(chk), show=pct, ok=lambda v: F(v).denominator <= 2,
             wrong=[(other(F(100 + up, 100) * F(100 - down, 100)), "Uses the radius once. Volume depends on its square."), (F(abs(2 * up - down)), "Adds the percent changes."), (F(abs(up - down)), "Subtracts the percents."), (k * 100 if k < 2 else None, "The new volume as a percent of the old, not the change."), (other(F(100 + up, 100) ** 2), "Leaves out the change in height."),
                    (other(F(100 + up, 100) * F(100 - down, 100) ** 2), "Squares the height instead of the radius."), (F(up + down), "Adds the two percents."), (key + 10, "Close, but no right step leads to it."), (abs(key - 10), "Close, but no right step leads to it."), (F(down), "The change in height alone.")],
             step=f"Volume scales by ${dec(F(100 + up, 100))}^2 \\times {dec(F(100 - down, 100))} = {dec(k)}$.", trap="The radius is squared in the volume formula, so its change counts twice.",
             full=f"$V = \\pi r^2 h$. The new volume is ${dec(F(100 + up, 100))}^2 \\times {dec(F(100 - down, 100))} = {dec(k)}$ times the old one. That is {'an increase' if k > 1 else 'a decrease'} of {pct(key)}.",
             how="Scaled the formula, then checked with a real cylinder of radius 20 and height 200.")


@gre(f"{GEO}.polygons", 4, "diagonal and perimeter")
def diagonal_and_perimeter(r):
    k = r.randrange(1, 6)
    a, b, d = (k * v for v in r.choice(TRIPLES))
    if a * b > 3000:
        return None
    s = 2 * (a + b)
    x = [(w, s // 2 - w) for w in range(1, s // 4 + 1) if w * w + (s // 2 - w) ** 2 == d * d]
    return Q(f"A rectangle has a perimeter of {s} and a diagonal of length {d}. What is the area of the rectangle?", F((a + b) ** 2 - d * d, 2), only(x)[0] * only(x)[1],
             wrong=[(d * (a + b), "Multiplies the diagonal by half the perimeter."), ((a + b) ** 2 - d * d, "Forgets to divide by 2. This is $2lw$, not $lw$."), (d * d, "Squares the diagonal."), (F(a * b, 2), "The area of one of the two triangles."), (F(s * d, 4) if s * d % 4 == 0 else None, "Halves the product of perimeter and diagonal twice."), ((a + b) ** 2, "Squares half the perimeter."),
                    ((a + b) ** 2 // 4, "Treats the rectangle as a square."), (a * b + a, "Close, but no right step leads to it."), (a * b - b, "Close, but no right step leads to it."), (s * d // 2, "Halves the product of perimeter and diagonal.")],
             step="You need only the product $lw$. Square the sum: $(l + w)^2 = l^2 + w^2 + 2lw$.", trap="You do not need the sides. If you do hunt for them, look for a familiar right triangle.",
             full=f"$l + w = {a + b}$ and $l^2 + w^2 = {d}^2 = {d * d}$. So $2lw = {(a + b) ** 2} - {d * d} = {(a + b) ** 2 - d * d}$ and $lw = {a * b}$. (The sides are {a} and {b}.)",
             how="Used the square of the sum, then checked by finding the sides.")


@gre(f"{GEO}.circles", 3, "arc length and sector area")
def arc_to_area(r):
    rad, deg = r.choice([6, 8, 9, 10, 12, 15, 18, 24]), r.choice([30, 40, 45, 60, 72, 80, 90, 120, 135, 150])
    arc, area = F(2 * rad * deg, 360), F(rad * rad * deg, 360)
    if arc.denominator != 1 or area.denominator > 2:
        return None
    pi = lambda v: f"${num(v) if v != 1 else ''}\\pi$"  # noqa: E731
    fig = {"kind": "geometry", "points": {"O": [0, 0], "A": {"from": "O", "dist": rad, "angle": 0}, "B": {"from": "O", "dist": rad, "angle": deg}}, "circles": [{"center": "O", "radius": rad}], "segments": [["O", "A"], ["O", "B"]], "angles": [{"at": "O", "from": "A", "to": "B", "label": f"{deg}°"}], "marks": [{"point": "O", "dot": True}, {"point": "A"}, {"point": "B"}]}
    return Q(f"$O$ is the center of the circle, and the length of minor arc $AB$ is {pi(arc)}. What is the area of the smaller sector $AOB$?", area, arc * rad / 2, show=pi, figure=fig,
             wrong=[(F(rad * rad), "The area of the whole circle."), (arc, "The arc length again."), (area * 2, "Forgets the half: the area is half of arc times radius."), (F(rad * rad) - area, "The larger sector."), (arc * rad * rad / 2, "Squares the radius twice."), (F(rad), "The radius."), (F(arc * arc, 4), "Uses the arc as if it were the diameter."), (area / 2, "Halves once too often."), (F(2 * rad), "The circumference."), (F(rad * rad * deg, 180) + arc, "Close, but no right step leads to it.")],
             step=f"The arc is {m(F(deg, 360))} of the circumference, so the circumference is {pi(F(2 * rad))} and the radius is {rad}.", trap="Find the radius first. The arc length is not the area, and the same fraction applies to both.",
             full=f"{deg}° is {m(F(deg, 360))} of a full turn. ${num(F(deg, 360))} \\times 2\\pi r = {num(arc)}\\pi$ gives $r = {rad}$. The sector is {m(F(deg, 360))} of $\\pi \\times {rad}^2 = {rad * rad}\\pi$, which is {pi(area)}.",
             how="Took the same share of the circle's area, then checked with half of arc times radius.")


# ---- data analysis ----
@gre(f"{DATA}.averages", 2, "averages as totals")
def one_value_removed(r):
    n, avg, new = r.randrange(5, 13), r.randrange(20, 90), r.choice([-6, -5, -4, -3, -2, 2, 3, 4, 5, 6])
    gone = n * avg - (n - 1) * (avg + new)
    if gone < 1 or gone == avg:
        return None
    what, unit = r.choice([("packages", "pounds"), ("interviews", "minutes"), ("trees", "feet")])
    label = {"packages": "average (arithmetic mean) weight", "interviews": "average (arithmetic mean) length", "trees": "average (arithmetic mean) height"}[what]
    return Q(f"The {label} of {n} {what} is {avg} {unit}. When one of them is left out, the {label.split(' (')[0]} of the remaining {n - 1} is {avg + new} {unit}. What is the {label.split()[-1]}, in {unit}, of the one left out?", gone,
             only(x for x in range(1, 2000) if F(n * avg - x, n - 1) == avg + new),
             wrong=[(avg + new, "The new average."), (abs(new), "The change in the average."), (avg, "The old average."), (avg - new, "Moves the average the other way once, ignoring how many items there are."), (avg + (n - 1) * new, "Gets the direction backward."), (avg - n * new, f"Uses {n} items where only {n - 1} remain."), (n * abs(new), "The change times the old count."), ((n - 1) * abs(new), "The change times the new count."), (2 * avg + new, "Adds the averages."), (avg - (n - 2) * new, "One item too few.")],
             step=f"Work with totals: {n} × {avg} = {n * avg} before and {n - 1} × {avg + new} = {(n - 1) * (avg + new)} after.", trap="Averages of different-sized groups cannot be subtracted. Totals can.",
             full=f"The one left out accounts for the whole drop in the total: {n * avg} − {(n - 1) * (avg + new)} = {gone} {unit}. " + ("The average went up, so it was a below-average one." if new > 0 else "The average went down, so it was an above-average one."),
             how="Compared the totals, then checked by trying every whole number.")


@gre(f"{DATA}.averages", 3, "a combined average leans toward the bigger group")
def which_group_is_bigger(r):
    a, b = r.sample(range(60, 96), 2)
    if abs(a - b) < 6:
        return None
    w = r.choice([F(1, 2), F(1, 3), F(2, 3), F(1, 4), F(3, 4), F(2, 5), F(3, 5)])
    avg = a * w + b * (1 - w)
    if avg.denominator > 2:
        return None
    key = "A" if w > F(1, 2) else "B" if w < F(1, 2) else "C"
    pairs = [(i, j) for i in range(1, 60) for j in range(1, 60) if a * i + b * j == avg * (i + j)]
    mid = F(a + b, 2)
    return Q(qc(f"The average (arithmetic mean) score of the morning class on a quiz was {a}. The average score of the evening class was {b}. The average score of all the students in the two classes was {dec(avg)}.", "The number of students in the morning class", "The number of students in the evening class"), key, relate(pairs), kind="qc",
             wrong=[("A", f"That would pull the combined average closer to {a}."), ("B", f"That would pull the combined average closer to {b}."), ("C", f"Equal classes would average exactly {dec(mid)}."), ("D", "You cannot find the sizes, but you can find their ratio, and that is enough to compare them.")],
             step=f"Compare {dec(avg)} with the midpoint of {a} and {b}, which is {dec(mid)}.", trap="The class sizes are unknown, which makes D tempting. The three averages still fix the ratio of the sizes.",
             full=f"If the classes were the same size, the combined average would be {dec(mid)}. It is {dec(avg)}" + (", so the classes are the same size." if key == "C" else f", which is closer to {a if key == 'A' else b}, so the {'morning' if key == 'A' else 'evening'} class is larger."),
             how="Compared with the midpoint, then checked every pair of class sizes up to 59.")


@gre(f"{DATA}.counting", 3, "count the cases you want")
def pick_a_committee(r):
    a, b, k = r.randrange(4, 9), r.randrange(3, 8), r.choice([3, 4])
    x, y, group = r.choice([("editors", "designers", "a review team"), ("sopranos", "tenors", "a small ensemble"), ("teachers", "parents", "a planning committee"), ("botanists", "chemists", "a field crew")])
    t = a + b
    key = comb(t, k) - comb(a, k) - comb(b, k)
    slow = sum(1 for g in combinations(range(t), k) if 0 < sum(i < a for i in g) < k)
    return Q(f"How many different groups of {k} people can be chosen from {a} {x} and {b} {y} to form {group} if the group must include at least one {x[:-1]} and at least one {y[:-1]}?", key, slow,
             wrong=[(comb(t, k), "Counts every group, including those with only one kind of person."), (comb(t, k) - comb(a, k), f"Removes the groups with only {x} but not those with only {y}."), (comb(t, k) - comb(b, k), f"Removes the groups with only {y} but not those with only {x}."), (a * b * comb(t - 2, k - 2), "Picks one of each first, then fills up. That counts the same group more than once."), (a * b, f"Picks only one {x[:-1]} and one {y[:-1]}."), (comb(a, k) + comb(b, k), "Counts the groups you should remove."),
                    (comb(a, 2) * b if k == 3 else comb(a, 2) * comb(b, 2), "Counts only one of the possible splits."), (comb(b, 2) * a if k == 3 else comb(a, 3) * b, "Counts only one of the possible splits."), (comb(t, k) - 1, "Removes one group in place of all the bad ones.")],
             step=f"Count all the groups, then take away those with only {x} and those with only {y}.", trap="Choosing one of each first and then filling the other places counts the same group several times.",
             full=f"All groups: $\\binom{{{t}}}{{{k}}} = {comb(t, k)}$. Only {x}: $\\binom{{{a}}}{{{k}}} = {comb(a, k)}$. Only {y}: $\\binom{{{b}}}{{{k}}} = {comb(b, k)}$. That leaves {comb(t, k)} − {comb(a, k)} − {comb(b, k)} = {key}.",
             how="Subtracted the unwanted groups, then checked by listing every group.")


@gre(f"{DATA}.probability", 3, "draws without putting back")
def two_the_same(r):
    a, b = r.randrange(3, 10), r.randrange(3, 10)
    t = a + b
    diff = r.random() < .5
    balls = [0] * a + [1] * b
    pairs = list(permutations(range(t), 2))
    hit = sum((balls[i] != balls[j]) == diff for i, j in pairs)
    same = F(a * (a - 1) + b * (b - 1), t * (t - 1))
    key = 1 - same if diff else same
    x, y, bag = r.choice([("red", "blue", "marbles"), ("black", "white", "buttons"), ("green", "yellow", "tokens")])
    return Q(f"A bag holds {a} {x} {bag} and {b} {y} {bag}. Two {bag} are drawn at random, one after the other, without replacement. What is the probability that the two are {'different colors' if diff else 'the same color'}?", key, F(hit, len(pairs)), ok=lambda v: 0 < v < 1,
             wrong=[(1 - key, f"The probability of {'the same color' if diff else 'different colors'}."), (F(a * a + b * b, t * t), "Puts the first one back before drawing the second."), (F(2 * a * b, t * t), "Puts the first one back before drawing the second."), (F(a * b, t * (t - 1)), f"Counts only one order: {x} then {y}."), (F(a * (a - 1), t * (t - 1)), f"Counts only two {x}."), (F(b * (b - 1), t * (t - 1)), f"Counts only two {y}."), (F(1, 2), "Assumes the two outcomes are equally likely."), (F(a, t), f"The chance that the first one is {x}."), (F(b, t), f"The chance that the first one is {y}.")],
             step=f"After the first draw only {t - 1} are left, and one color has one fewer.", trap=f"{'Either color can come first, so there are two orders to add.' if diff else 'Two cases count: both ' + x + ' and both ' + y + '. Add them.'}",
             full=(f"{x.capitalize()} then {y}: ${fr(a, t)} \\times {fr(b, t - 1)}$. {y.capitalize()} then {x} is the same size. Together: {m(key)}." if diff else f"Both {x}: ${fr(a, t)} \\times {fr(a - 1, t - 1)}$. Both {y}: ${fr(b, t)} \\times {fr(b - 1, t - 1)}$. Together: {m(key)}."),
             how="Multiplied along each branch, then checked by listing every ordered pair.")


@gre(f"{DATA}.data_interpretation", 2, "percent change from a chart")
def biggest_percent_jump(r):
    years = list(range(r.choice([2016, 2017, 2018]), 2030))[:6]
    want = r.randrange(5)
    for _ in range(200):  # until the answer lands where we want it, so no pair of years is a favourite
        vals = [r.randrange(20, 60, 5)]
        while len(vals) < 6:
            vals.append(max(10, vals[-1] + r.choice([-10, 5, 10, 10, 15, 20, 25])))
        jumps = [F(vals[i + 1] - vals[i], vals[i]) for i in range(5)]
        if jumps.index(max(jumps)) == want:
            break
    ch = [F(vals[i + 1] - vals[i], vals[i]) for i in range(5)]
    raw = [vals[i + 1] - vals[i] for i in range(5)]
    best = max(ch)
    if best <= 0 or ch.count(best) > 1 or raw.index(max(raw)) == ch.index(best) and r.random() < .6 or len({*raw}) < 3:
        return None
    # Second method: compare by cross multiplying.
    j = 0
    for i in range(1, 5):
        if raw[i] * vals[j] > raw[j] * vals[i]:
            j = i
    lab = lambda i: f"From {years[i]} to {years[i + 1]}"  # noqa: E731
    what, unit = r.choice([("Books lent by a village library", "thousands"), ("Visitors to a botanical garden", "thousands"), ("Bicycles sold by a cooperative", "hundreds")])
    return Q(f"The chart shows {what[0].lower() + what[1:]}, in {unit}, for six years. Between which two consecutive years was the percent increase greatest?", lab(ch.index(best)), lab(j), keep=True,
             wrong=[(lab(i), ("" if raw[i] > 0 else "This was not an increase. ") + f"From {vals[i]} to {vals[i + 1]} is {'a change' if raw[i] <= 0 else 'an increase'} of {num(raw[i])} on {vals[i]}, about {round(float(ch[i]) * 100)} percent.") for i in range(5)],
             figure={"kind": "chart", "type": "bar", "categories": [str(y) for y in years], "series": [{"name": what, "data": vals}], "y": {"min": 0, "label": f"{unit.capitalize()}"}, "caption": what},
             step="Divide each rise by the bar it starts from.", trap="The tallest step up is not always the largest percent increase. A small rise from a low bar can beat it.",
             full="; ".join(f"{years[i]} to {years[i + 1]}: {vals[i]} to {vals[i + 1]}, {round(float(ch[i]) * 100):+d}%" for i in range(5)) + f". The greatest is {lab(ch.index(best))[0].lower() + lab(ch.index(best))[1:]}.",
             how="Divided each change by its starting value, then checked by comparing the fractions pair by pair.")


@gre(f"{DATA}.data_interpretation", 3, "read a table, then take a percent")
def share_of_the_total(r):
    region = r.sample(["North", "South", "East", "West", "Central", "Coastal"], 4)
    rows = [[n, r.randrange(12, 60) * 10, r.randrange(12, 60) * 10] for n in region]
    i = r.randrange(4)
    ta, tb = sum(x[1] for x in rows), sum(x[2] for x in rows)
    a, b = F(rows[i][1] * 100, ta), F(rows[i][2] * 100, tb)
    key = abs(b - a)
    y = r.choice([2021, 2022, 2023, 2024])
    if key < 2:
        return None
    ans = F(int(key * 10 + F(1, 2)), 10)
    slow = round(abs(rows[i][2] / tb - rows[i][1] / ta) * 1000)
    if abs(key * 10 - int(key * 10) - F(1, 2)) < F(1, 50):
        return None
    word = "increase" if b > a else "decrease"
    return Q(f"The table shows the number of new accounts a credit union opened in each region. From {y} to {y + 1}, by how many percentage points did the {region[i]} region's share of all new accounts {word}?\n\nGive your answer to the nearest 0.1.", ans, F(slow, 10), kind="number", tolerance="0.05",
             figure={"kind": "table", "columns": ["Region", str(y), str(y + 1)], "rows": rows, "caption": "New accounts by region"},
             step="Find the region's share of the total in each year, then subtract the shares.", trap="A share needs the column total, which the table does not print. Add the column first.",
             full=f"Totals: {ta:,} in {y} and {tb:,} in {y + 1}. {region[i]}: {rows[i][1]} ÷ {ta:,} is about {float(a):.2f}%, and {rows[i][2]} ÷ {tb:,} is about {float(b):.2f}%. The difference is about {dec(ans)} percentage points.",
             how="Computed both shares exactly, then checked in decimals.")


@gre(f"{DATA}.data_interpretation", 2, "compare two lines on a chart")
def gap_between_lines(r):
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"]
    cost = [r.randrange(20, 45, 5) for _ in months]
    rev = [x + r.choice([-10, -5, 5, 10, 15, 20, 25]) for x in cost]
    cut = r.choice([10, 15])
    key = sum(a - b > cut for a, b in zip(rev, cost))
    at_least = sum(a - b >= cut for a, b in zip(rev, cost))
    if key in (0, 8) or at_least == key:
        return None
    ups = [months[i] for i in range(8) if rev[i] - cost[i] > cut]
    shop = r.choice(["a bakery", "a bookshop", "a repair shop"])
    return Q(f"The chart shows the monthly revenue and cost of {shop}, in thousands of dollars. (Profit is revenue minus cost.) In how many of the eight months was the profit greater than {usd(cut * 1000)}?", key, len([1 for i in range(8) if cost[i] + cut < rev[i]]), kind="one",
             figure={"kind": "chart", "type": "line", "categories": months, "series": [{"name": "Revenue", "data": rev}, {"name": "Cost", "data": cost}], "y": {"min": 0, "step": 10, "label": "Thousands of dollars"}},
             wrong=[(at_least, f"Counts months when the profit was exactly {usd(cut * 1000)}. The question says greater."), (sum(a > b for a, b in zip(rev, cost)), "Counts every month with any profit."), (sum(a < b for a, b in zip(rev, cost)), "Counts the months with a loss."), (8 - key, "Counts the months that do not qualify."), (key + 1, "One month too many. Check each gap against the scale."), (key - 1, "One month too few. Check each gap against the scale."), (key + 2, "Two months too many."), (key - 2, "Two months too few."), (key + 3, "Three months too many.")],
             ok=lambda v: 0 <= v <= 8, step=f"Look for months where the revenue point is more than {cut} above the cost point.", trap=f"A gap of exactly {cut} does not count.",
             full="Revenue less cost, month by month: " + ", ".join(f"{mo} {num(a - b)}" for mo, a, b in zip(months, rev, cost)) + f". More than {cut}: {', '.join(ups)}, so {key}.",
             how="Subtracted month by month, then checked by comparing the lines directly.")


@gre(f"{DATA}.distributions", 3, "standard deviations from the mean")
def normal_share(r):
    mean, sd = r.randrange(40, 600, 10), r.choice([4, 5, 6, 8, 10, 12, 15, 20])
    lo, hi = r.choice([(-2, -1), (1, 2), (-1, 2), (-2, 1), (-1, 1), (0, 2), (-2, 0), (-1, None), (1, None), (None, -1), (2, None), (None, 1)])
    area = {(-3, -2): 2, (-2, -1): 14, (-1, 0): 34, (0, 1): 34, (1, 2): 14, (2, 3): 2}
    if mean < 4 * sd:
        return None
    key = sum(v for (a, b), v in area.items() if (lo is None or a >= lo) and (hi is None or b <= hi))
    below = {None: None, -2: 2, -1: 16, 0: 50, 1: 84, 2: 98}
    chk = (100 if hi is None else below[hi]) - (0 if lo is None else below[lo])
    at = lambda k: mean + k * sd  # noqa: E731
    what, unit = r.choice([("weights of the parcels a depot handles", "grams"), ("lifetimes of a certain battery", "hours"), ("lengths of the calls to a help line", "seconds")])
    where = f"greater than {at(lo)}" if hi is None else f"less than {at(hi)}" if lo is None else f"between {at(lo)} and {at(hi)}"
    return Q(f"The {what} are normally distributed with a mean of {mean} {unit} and a standard deviation of {sd} {unit}. Approximately what percent of them are {where} {unit}?\n\n(In a normal distribution, about 34 percent of the values lie between the mean and 1 standard deviation above it, about 14 percent between 1 and 2 above it, and about 2 percent more than 2 above it.)", key, chk, show=pct,
             wrong=[(v, why) for v, why in [(2, "The share more than 2 standard deviations out on one side."), (14, "The share between 1 and 2 standard deviations on one side."), (16, "The share more than 1 standard deviation out on one side."), (34, "The share within 1 standard deviation on one side only."), (48, "The share within 2 standard deviations on one side only."), (50, "Half of the distribution."), (68, "The share within 1 standard deviation on both sides."), (82, "The share from 1 below the mean to 2 above it, or the reverse."), (84, "The share on one side of a point 1 standard deviation out."), (96, "The share within 2 standard deviations on both sides.")]],
             step="Turn each number into standard deviations from the mean: " + " and ".join(f"{at(k)} is {'the mean' if k == 0 else plural(abs(k), 'standard deviation') + (' above' if k > 0 else ' below')}" for k in (lo, hi) if k is not None) + ".",
             trap="The curve is symmetric, so the same shares hold below the mean. Add the pieces on both sides when the range crosses the mean." if lo is not None and hi is not None else "Do not stop at one piece. Include everything out to the end of the curve.",
             full=f"The pieces from left to right are 2, 14, 34, 34, 14 and 2 percent. Adding those that are {where} gives {key} percent.",
             how="Added the pieces of the curve, then checked by subtracting cumulative shares.")


@gre("quant.data_analysis.spread", 3, "what changes a standard deviation")
def spread_of_a_list(r):
    base = sorted(r.sample(range(2, 40), 5))
    kind = r.choice(["shift", "stretch", "squeeze", "flip", "reach"])
    k = r.choice([3, 5, 10, 20])
    other = {"shift": [x + k for x in base], "stretch": [2 * x for x in base], "squeeze": [F(x, 2) + 10 if x % 2 == 0 else None for x in base], "flip": sorted(50 - x for x in base), "reach": base[:-1] + [base[-1] + k]}[kind]
    if None in other or other == base:
        return None
    other = [int(x) for x in other]
    turned = kind in ("stretch", "squeeze", "reach") and r.random() < .5
    var = lambda xs: F(sum(x * x for x in xs), len(xs)) - F(sum(xs), len(xs)) ** 2  # noqa: E731
    gaps = lambda xs: F(sum((a - b) ** 2 for a in xs for b in xs), 2 * len(xs) ** 2)  # noqa: E731
    key = "A" if var(base) > var(other) else "B" if var(base) < var(other) else "C"
    say = {"shift": f"Each number in $S$ is {k} more than one in $R$. Sliding a list along does not change how spread out it is.", "stretch": "Each number in $S$ is twice one in $R$, so every gap doubles and the spread doubles.", "squeeze": "Each number in $S$ is half of one in $R$, plus 10. The gaps are halved, so the spread is halved.",
           "flip": "Each number in $S$ is 50 minus one in $R$. That mirrors the list, and the gaps stay the same size.", "reach": f"The lists match except that the largest number in $S$ is {k} further out, which spreads it more."}[kind]
    if turned:
        base, other, key = other, base, {"A": "B", "B": "A"}[key]
        say = say.replace("$R$", "$_$").replace("$S$", "$R$").replace("$_$", "$S$")
    L = lambda xs: ", ".join(map(str, xs))  # noqa: E731
    return Q(qc(f"List $R$: {L(base)}\n\nList $S$: {L(other)}", "The standard deviation of the numbers in $R$", "The standard deviation of the numbers in $S$"), key, relate([(gaps(base), gaps(other))]), kind="qc",
             wrong=[("A", "Compare the gaps between the numbers, not their size."), ("B", "Compare the gaps between the numbers, not their size."), ("C", "The gaps are not the same in the two lists."), ("D", "Both lists are given in full, so both standard deviations are fixed.")],
             step="Standard deviation depends only on how far apart the numbers are.", trap="No calculation is needed. A list of larger numbers does not have to have a larger standard deviation.", full=say,
             how="Computed both variances exactly, then checked using the gaps between every pair.")


@gre(f"{DATA}.averages", 3, "how far an unknown can move the median")
def possible_medians(r):
    xs = sorted(r.sample(range(3, 40), 6))
    lo, hi = xs[2], xs[3]
    if hi - lo < 3:
        return None
    vals = sorted({xs[1], lo, r.randrange(lo + 1, hi), hi, xs[4], F(lo + hi, 2)})
    good = [v for v in vals if lo <= v <= hi]
    medians = {sorted([*xs, F(k, 2)])[3] for k in range(-40, 160)}
    shown = r.sample(xs, 6)
    return Q(f"A list has seven numbers: {', '.join(map(str, shown))} and $x$. Which of the following could be the median of the list?\n\nIndicate all such values.", good, [v for v in vals if v in medians], kind="many", show=lambda v: dec(v),
             options=[(v, v in good, f"The median cannot fall below {lo}." if v < lo else f"The median cannot rise above {hi}." if v > hi else f"Happens when $x$ is {dec(v)}" + (" or less." if v == lo else " or more." if v == hi else ".")) for v in vals],
             step=f"Put the six known numbers in order: {', '.join(map(str, xs))}. The median of seven is the 4th.", trap="The list is not given in order. Sort it before you find the middle.",
             full=f"If $x$ is small, the 4th number is {lo}. If $x$ is large, it is {hi}. If $x$ lies between them, the median is $x$ itself. So the median can be any value from {lo} to {hi}.",
             how="Found the range by moving x, then checked half steps from -20 to 80.")
