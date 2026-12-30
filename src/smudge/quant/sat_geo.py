"""SAT Math templates: more geometry and trigonometry. Where the ACT asks the same thing, the idea is registered for both."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial, wraps
from math import cos, isqrt, radians, sin

from smudge.quant.kit import TRIPLES, Q, dec, fr, lin, m, num, only, poly, root, signed, surd, template

sat, act = partial(template, "sat"), partial(template, "act")
GEO = "math.geometry_trig"
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731
_pi = lambda v: (f"${'' if F(v) == 1 else num(v)}\\pi$" if F(v).denominator == 1 else f"$\\frac{{{'' if F(v).numerator == 1 else F(v).numerator}\\pi}}{{{F(v).denominator}}}$")  # noqa: E731


def _other(fn):
    """The same idea with other numbers, for a second test whose first variants would come out the same."""
    @wraps(fn)
    def make(r):
        r.random()
        return fn(r)
    return make


# ---- lines, angles, triangles ----
@sat(f"{GEO}.lines_angles_triangles", 2, "angles where a line crosses two parallel lines")
@act("math.geometry.triangles", 2, "angles where a line crosses two parallel lines")
def across_two_parallels(r):
    x, a = r.randrange(8, 30), r.randrange(2, 6)
    big = a * x + r.randrange(-10, 21)
    b = big - a * x
    small = 180 - big
    if not 95 <= big <= 150 or b == 0:
        return None
    # the marked angles: (ax + b) at the top line, small at the bottom line, same side inside
    t = radians(small)
    dx = 3 * cos(t) / sin(t)
    return Q(f"In the figure, line $m$ is parallel to line $n$, and line $t$ crosses both lines. What is the value of $x$?", x, only(k for k in range(1, 180) if a * k + b + small == 180), ok=WHOLE,
             wrong=[(F(small - b, a), "Sets the two angles equal. One is obtuse and the other is acute, so they add to 180° instead."), (big, "The measure of the larger angle, not $x$."), (F(90 - small - b, a), "Makes the angles add to 90°."), (small, "The measure of the smaller angle, not $x$."), (F(180 - b, a), f"Leaves out the {small}°."), (F(180 - small + b, a), "Has a sign error when moving the constant.")],
             figure={"kind": "geometry", "points": {"P": [0, 3], "R": [8, 3], "U": [0, 0], "V": [8, 0], "A": [round(3 + dx, 3), 3], "B": [3, 0], "T": [round(3 + dx * 1.5, 3), 4.5], "W": [round(3 - dx * .5, 3), -1.5]},
                     "segments": [{"ends": ["P", "R"], "arrows": 1, "extend": "both"}, {"ends": ["U", "V"], "arrows": 1, "extend": "both"}, {"ends": ["W", "T"], "extend": "both"}], "labels": [{"at": [8.5, 3.35], "text": "m"}, {"at": [8.5, .35], "text": "n"}, {"at": [round(3 + dx * 1.5 + .4, 3), 4.6], "text": "t"}],
                     "angles": [{"at": "A", "from": "R", "to": "B", "label": f"({lin(a, b)})°"}, {"at": "B", "from": "V", "to": "A", "label": f"{small}°"}], "marks": [{"point": p, "label": False} for p in "PRUVABTW"]},
             step=f"The two marked angles are inside the parallel lines and on the same side of $t$, so they add to 180°.", trap="Angles made by one line crossing two parallel lines are either equal or add to 180°. Decide which before you write the equation.", full=f"${lin(a, b)} + {small} = 180$, so ${a}x = {180 - small - b}$ and $x = {x}$.", how="Solved the angle sum, then tried every whole number.")


@sat(f"{GEO}.lines_angles_triangles", 1, "matching angles of similar triangles are equal")
def matching_angles(r):
    a, b = r.randrange(25, 80), r.randrange(25, 80)
    c_ = 180 - a - b
    if len({a, b, c_}) < 3 or c_ < 20 or 90 in (a, b, c_):
        return None
    T, U = r.choice([("ABC", "DEF"), ("PQR", "XYZ"), ("JKL", "RST")])
    ang = dict(zip(T, (a, b, c_)))
    i = 2
    return Q(f"Triangle ${T}$ is similar to triangle ${U}$, where ${T[0]}$ corresponds to ${U[0]}$ and ${T[1]}$ corresponds to ${U[1]}$. In triangle ${T}$, the measure of angle ${T[0]}$ is {a}° and the measure of angle ${T[1]}$ is {b}°. What is the measure, in degrees, of angle ${U[2]}$?", ang[T[i]], only(k for k in range(1, 180) if k + a + b == 180), kind="number",
             step=f"Angle ${U[2]}$ matches angle ${T[2]}$, and the angles of a triangle add to 180°.", trap="Similar triangles can have different side lengths, but matching angles are always equal.", full=f"Angle ${T[2]}$ is 180 − {a} − {b} = {c_} degrees, so angle ${U[2]}$ is {c_} degrees as well.", how="Used the angle sum, then tried every whole number of degrees.")


@sat(f"{GEO}.lines_angles_triangles", 3, "equal sides, equal angles, then the straight line")
@act("math.geometry.triangles", 3, "equal sides, equal angles, then the straight line")
def equal_sides_outside_angle(r):
    top = r.randrange(24, 130, 2)
    base = F(180 - top, 2)
    out = 180 - base
    if top in (60, 90) or base == top:
        return None
    y = 3 * sin(radians(float(base))) / cos(radians(float(base)))
    if not 1.2 < y < 9:
        return None
    return Q(f"In triangle $ABC$ shown, $AB = AC$, and point $D$ lies on the line through $B$ and $C$. The measure of angle $A$ is {top}°. What is the measure of angle $ACD$?", out, top + base, show=lambda v: f"{num(v)}°",
             wrong=[(base, "The measure of angle $ACB$, which is next to the angle asked for."), (180 - top, "Leaves out that angle $A$ is only one of the three angles inside the triangle."), (180 - F(top, 2), "Halves angle $A$ instead of sharing the rest between the two equal angles."), (F(180 + top, 1), "Adds instead of subtracting."), (90 + top if 90 + top < 180 else None, "Treats angle $B$ as a right angle."), (2 * base if 2 * base != 180 - top else None, "Doubles the base angle.")], ok=lambda v: 0 < v < 180,
             figure={"kind": "geometry", "points": {"B": [0, 0], "C": [6, 0], "A": [3, round(y, 3)], "D": [9, 0]}, "segments": [{"ends": ["B", "A"], "ticks": 1}, {"ends": ["A", "C"], "ticks": 1}, {"ends": ["B", "D"]}], "angles": [{"at": "A", "from": "B", "to": "C", "label": f"{top}°"}]},
             step=f"Angles $B$ and $C$ inside the triangle are equal, so each is (180° − {top}°) ÷ 2 = {num(base)}°.", trap="The equal angles are across from the equal sides. Angle $A$ is the one left over.", full=f"Angle $ACB$ and angle $ACD$ make a straight line, so angle $ACD$ is 180° − {num(base)}° = {num(out)}°.", how="Used the straight line, then checked with the sum of the two far angles.")


@sat(f"{GEO}.lines_angles_triangles", 3, "what is enough to prove two triangles similar")
def enough_for_similar(r):
    a, b = r.randrange(25, 80), r.randrange(25, 80)
    c_ = 180 - a - b
    p, q, k = r.randrange(4, 12), r.randrange(4, 12), r.choice([2, 3])
    if len({a, b, c_}) < 3 or c_ < 20 or p == q:
        return None
    key = f"The measure of angle $F$ is {c_}°."
    # angle A = a, angle B = b, angle D = a are given.
    return Q(f"In triangles $ABC$ and $DEF$, angles $A$ and $D$ each have a measure of {a}°, and the measure of angle $B$ is {b}°. Which additional piece of information is sufficient to prove that triangle $ABC$ is similar to triangle $DEF$, where $A$, $B$, and $C$ correspond to $D$, $E$, and $F$?", key, f"The measure of angle $F$ is {only(k2 for k2 in range(1, 180) if a + k2 + b == 180)}°.",
             wrong=[(f"The length of $\\overline{{AB}}$ is {p}, and the length of $\\overline{{DE}}$ is {k * p}.", "One pair of sides with one pair of angles is not enough."), (f"The measure of angle $F$ is {b}°.", f"Angle $F$ corresponds to angle $C$, which measures {c_}°."), (f"The length of $\\overline{{BC}}$ is {q}, and the length of $\\overline{{EF}}$ is {k * q}.", "One pair of sides with one pair of angles is not enough."), (f"The measure of angle $C$ is {c_}°.", f"This was already known from the {a}° and the {b}°. It says nothing new about triangle $DEF$.")],
             step=f"Two pairs of equal matching angles prove that triangles are similar.", trap="Match the letters in order: $F$ goes with $C$, not with $B$.", full=f"Angle $C$ is 180 − {a} − {b} = {c_} degrees. If angle $F$ is also {c_}°, then two pairs of matching angles are equal, and the triangles are similar.", how="Found the third angle, then tested what each choice adds.")


@sat(f"{GEO}.lines_angles_triangles", 4, "turn a ratio of parts into a ratio of whole sides")
def part_to_whole_side(r):
    k, d = r.choice([2, 3, 4, F(1, 2), F(3, 2)]), r.randrange(6, 40)
    base = d * (1 + k)
    if not WHOLE(base):
        return None
    at = round(float(1 / (1 + F(k))), 4)
    say = {2: "twice", 3: "3 times", 4: "4 times", F(1, 2): "half", F(3, 2): "1.5 times"}[k]
    return Q(f"In triangle $PQR$ shown, points $S$ and $T$ lie on sides $\\overline{{PQ}}$ and $\\overline{{PR}}$, and $\\overline{{ST}}$ is parallel to $\\overline{{QR}}$. The length of $\\overline{{SQ}}$ is {say} the length of $\\overline{{PS}}$, and $ST = {d}$. What is the length of $\\overline{{QR}}$?", base, sum((d, d * F(k))), ok=lambda v: (F(v) * 10).denominator == 1, show=dec,
             wrong=[(d * F(k), "Compares $\\overline{PS}$ with $\\overline{SQ}$. The matching sides are $\\overline{PS}$ and the whole side $\\overline{PQ}$."), (F(2 * d), "Treats $S$ as the middle of the side."), (d * (2 + F(k)), "Counts one part too many in the whole side."), (d * (1 + F(k)) ** 2, "Uses the scale factor for areas."), (d + F(k), "Adds the ratio instead of multiplying by it.")],
             figure={"kind": "geometry", "points": {"P": [3, 6], "Q": [0, 0], "R": [9, 0], "S": {"on": ["P", "Q"], "at": at}, "T": {"on": ["P", "R"], "at": at}}, "polygons": [{"points": ["P", "Q", "R"]}], "segments": [{"ends": ["S", "T"], "arrows": 1, "label": str(d)}, {"ends": ["Q", "R"], "arrows": 1}]},
             step=f"If $PS$ is 1 part, then $SQ$ is {dec(k)} and the whole side $PQ$ is {dec(1 + F(k))} parts.", trap="The side of the large triangle is $\\overline{PQ}$, not $\\overline{SQ}$.", full=f"Triangles $PST$ and $PQR$ are similar with a ratio of 1 to {dec(1 + F(k))}. So $QR = {d} \\times {dec(1 + F(k))} = {num(base)}$.", how="Used the ratio of whole sides, then added the two parts of the base.")


act("math.geometry.triangles", 4, "turn a ratio of parts into a ratio of whole sides")(_other(part_to_whole_side))


# ---- right triangles and trigonometry ----
@sat(f"{GEO}.right_triangles_trig", 1, "use the Pythagorean theorem")
def shortcut_across(r):
    a, b, h = r.choice(TRIPLES)
    s = r.choice([1, 1, 2, 3])
    a, b, h = a * s, b * s, h * s
    if h > 90:
        return None
    ask = r.random() < .5
    if ask:
        st, key, chk = f"A rectangular garden is {b} meters long and {a} meters wide. A straight path runs from one corner to the opposite corner. What is the length, in meters, of the path?", h, isqrt(a * a + b * b)
    else:
        st, key, chk = f"A straight ramp is {h} feet long and rises a vertical distance of {min(a, b)} feet. What is the horizontal distance, in feet, that the ramp covers?", max(a, b), only(t for t in range(1, h) if t * t + min(a, b) ** 2 == h * h)
        if min(a, b) * 3 > h:
            return None
    return Q(st, key, chk, kind="number", step=f"The {'path is the hypotenuse' if ask else 'ramp is the hypotenuse'} of a right triangle.", trap="Add the squares only when the hypotenuse is the missing side.", full=(f"${a}^2 + {b}^2 = {a * a + b * b}$, and $\\sqrt{{{a * a + b * b}}} = {h}$." if ask else f"${h}^2 - {min(a, b)}^2 = {h * h - min(a, b) ** 2}$, and $\\sqrt{{{h * h - min(a, b) ** 2}}} = {max(a, b)}$."), how="Used the theorem, then checked with whole-number squares.")


@sat(f"{GEO}.right_triangles_trig", 3, "sides of a 45-45-90 triangle")
@act("math.geometry.trig", 3, "sides of a 45-45-90 triangle")
def equal_legs(r):
    h = r.randrange(6, 60, 2)
    leg2 = F(h * h, 2)
    ask = r.random() < .5
    T = lambda whole, times: f"${(str(whole) + ' + ') if whole else ''}{times if times != 1 else ''}\\sqrt{{2}}$"  # noqa: E731
    half = h // 2
    val = lambda w, t: w + t * 2**.5  # noqa: E731
    leg = float(leg2)**.5
    if ask:
        rows = [((h, h), ""), ((h, half), "Counts only one of the two legs."), ((0, h), "Adds the two legs and leaves out the hypotenuse."), ((h, 2 * h), "Uses the hypotenuse times $\\sqrt{2}$ for each leg. A leg is shorter than the hypotenuse."), ((0, 3 * half), "Treats all three sides as legs.")]
        goal = h + 2 * leg
    else:
        rows = [((0, half), ""), ((0, h), "Multiplies by $\\sqrt{2}$. That goes from a leg to the hypotenuse."), ((half, half), "Adds half of the hypotenuse, which is not a side."), ((0, 2 * h), "Multiplies by $2\\sqrt{2}$ instead of dividing by $\\sqrt{2}$.")]
        goal = leg
    key = only(t for t, _ in rows if abs(val(*t) - goal) < 1e-9)
    return Q(f"An isosceles right triangle has a hypotenuse of length {h} centimeters. What is the {'perimeter' if ask else 'length of one leg'}, in centimeters, of this triangle?", T(*rows[0][0]), T(*key), wrong=[(T(*t), w) for t, w in rows[1:]],
             step=f"Each leg is the hypotenuse divided by $\\sqrt{{2}}$: ${fr(h, root(2))} = {surd(2, half)}$.", trap="From leg to hypotenuse, multiply by $\\sqrt{2}$. From hypotenuse to leg, divide.", full=(f"The two legs add to ${surd(2, h)}$, so the perimeter is ${h} + {surd(2, h)}$ centimeters." if ask else f"Check: $2({surd(2, half)})^2 = {h * h} = {h}^2$."), how="Used the side ratio, then checked the size against the Pythagorean theorem.")


@sat(f"{GEO}.right_triangles_trig", 3, "similar right triangles share their trig ratios")
@act("math.geometry.trig", 3, "similar right triangles share their trig ratios")
def ratio_is_shared(r):
    a, b, h = r.choice([t for t in TRIPLES if t[2] < 30])
    k = r.choice([2, 3, 4])
    fn = r.choice(["sin", "cos", "tan"])
    # C and F are right angles, BC = a is opposite A.
    v = {"sin": F(a, h), "cos": F(b, h), "tan": F(a, b)}
    big = {"sin": F(k * a, k * h), "cos": F(k * b, k * h), "tan": F(k * a, k * b)}
    other = {"sin": F(b, h), "cos": F(a, h), "tan": F(b, a)}
    return Q(f"Triangle $ABC$ is similar to triangle $DEF$, where $A$ corresponds to $D$ and $C$ corresponds to $F$. Angles $C$ and $F$ are right angles. Each side of triangle $DEF$ is {k} times as long as the corresponding side of triangle $ABC$. If $AB = {h}$ and $BC = {a}$, what is the value of $\\{fn} D$?", v[fn], big[fn], show=m, shuffle=True,
             wrong=[(k * v[fn], f"Multiplies the ratio by {k}. Both sides grow by the same factor, so the ratio does not change."), (other[fn], "This is the ratio for angle $E$, the other acute angle."), (v[fn] / k, f"Divides the ratio by {k}. The ratio does not change."), (*((v["tan"], "This is the tangent of $D$.") if fn != "tan" else (v["sin"], "This is the sine of $D$.")),), (*((v["cos"], "This is the cosine of $D$.") if fn != "cos" else (v["sin"], "This is the sine of $D$.")),)],
             step=f"Angles $A$ and $D$ are equal, so $\\{fn} D = \\{fn} A$.", trap=f"The factor of {k} changes the lengths, not the ratios between them.", full=f"The other leg is $AC = \\sqrt{{{h}^2 - {a}^2}} = {b}$. So $\\{fn} A = {num(v[fn])}$, and $\\{fn} D$ is the same.", how="Used the small triangle, then the large one.")


@sat(f"{GEO}.right_triangles_trig", 2, "use a given ratio to find a side")
def side_from_a_ratio(r):
    a, b, h = r.choice([(3, 4, 5), (4, 3, 5), (5, 12, 13), (12, 5, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)])
    k, fn = r.randrange(2, 9), r.choice(["sin", "cos", "tan"])
    top, bot, s1, s2 = {"sin": (a, h, "BC", "AB"), "cos": (b, h, "AC", "AB"), "tan": (a, b, "BC", "AC")}[fn]
    return Q(f"In right triangle $ABC$, angle $C$ is the right angle and $\\{fn} A = {fr(top, bot)}$. If ${s2} = {bot * k}$, what is the length of $\\overline{{{s1}}}$?", top * k, only(t for t in range(1, 400) if F(t, bot * k) == F(top, bot)), kind="number",
             step={"sin": "Sine is opposite over hypotenuse", "cos": "Cosine is adjacent over hypotenuse", "tan": "Tangent is opposite over adjacent"}[fn] + f", so $\\{fn} A = \\frac{{{s1}}}{{{s2}}}$.", trap=f"The ratio does not say that ${s1}$ is {top}. It says how ${s1}$ compares with ${s2}$.", full=f"${fr(s1, bot * k)} = {fr(top, bot)}$, so ${s1} = {bot * k} \\times {fr(top, bot)} = {top * k}$.", how="Scaled the ratio, then tried every whole number.")


# ---- circles ----
@sat(f"{GEO}.circles", 1, "change degrees and radians")
def degrees_and_radians(r):
    d = r.choice([15, 20, 24, 36, 50, 54, 70, 72, 75, 80, 100, 105, 108, 110, 126, 140, 144, 160, 165, 200, 220, 250, 280, 310, 340])
    v = F(d, 180)
    return Q(f"An angle has a measure of {d}°. What is the measure of the angle in radians?", v, F(2 * d, 360), show=_pi, shuffle=True,
             wrong=[(F(d, 360), "Divides by 360. A full circle is $2\\pi$ radians, so 180° is $\\pi$ radians."), (F(180, d), "Turns the fraction upside down."), (F(d, 90), "Divides by 90 instead of 180."), (1 - v if v < 1 else None, "This is the measure of the supplementary angle.")],
             step=f"Multiply by $\\frac{{\\pi}}{{180}}$.", trap="180° is $\\pi$ radians. A full circle, 360°, is $2\\pi$ radians.", full=f"$\\frac{{{d}\\pi}}{{180}}$ is {_pi(v)} in lowest terms.", how="Used 180 degrees, then the share of a full circle.")


act("math.functions.trig_functions", 1, "change degrees and radians")(_other(degrees_and_radians))


@sat(f"{GEO}.circles", 2, "an arc is a share of the circumference")
@act("math.geometry.circles", 2, "an arc is a share of the circumference")
def arc_from_an_angle(r):
    R, d = r.randrange(3, 25), r.choice([30, 36, 40, 45, 60, 72, 80, 100, 120, 135, 144, 150])
    L = F(2 * R * d, 360)
    if L.denominator > 2:
        return None
    return Q(f"Points $A$ and $B$ lie on a circle with center $O$ and a radius of {R} inches. The measure of angle $AOB$ is {d}°. What is the length, in inches, of minor arc $AB$?", L, R * F(d, 180), show=_pi, shuffle=True,
             wrong=[(F(R * R * d, 360), "This is the number for the area of the sector, not for the length of the arc."), (F(R * d, 360), "Uses $\\pi r$ for the circumference instead of $2\\pi r$."), (F(4 * R * d, 360), "Uses the diameter as the radius."), (F(2 * R), "This is the whole circumference."), (2 * R - L, "This is the longer arc between the points.")],
             step=f"The arc is ${fr(d, 360)}$ of the circumference.", trap="Arc length uses the circumference, $2\\pi r$. The area of a sector uses $\\pi r^2$.", full=f"The circumference is ${2 * R}\\pi$. ${fr(d, 360)} \\times {2 * R}\\pi$ is {_pi(L)}.", how="Took a share of the circumference, then used radius times angle in radians.")


@sat(f"{GEO}.circles", 3, "move and resize a circle in its equation")
@act("math.geometry.circles", 3, "move and resize a circle in its equation")
def circle_moved(r):
    h, k, R = r.choice([-1, 1]) * r.randrange(1, 9), r.choice([-1, 1]) * r.randrange(1, 9), r.randrange(2, 7)
    dirn, d, s = r.choice(["left", "right", "up", "down"]), r.randrange(2, 8), r.choice([2, 3])
    h2, k2 = h + {"left": -d, "right": d}.get(dirn, 0), k + {"up": d, "down": -d}.get(dirn, 0)
    h3, k3 = h - {"left": -d, "right": d}.get(dirn, 0), k - {"up": d, "down": -d}.get(dirn, 0)
    if 0 in (h2, k2, h3, k3):
        return None
    E = lambda a, b, n: f"$(x {signed(-a)})^2 + (y {signed(-b)})^2 = {n}$"  # noqa: E731
    return Q(f"Circle $A$ in the $xy$-plane is defined by the equation {E(h, k, R * R)}. Circle $B$ is the result of shifting circle $A$ {dirn} {d} units and then making its radius {s} times as long. Which equation defines circle $B$?", E(h2, k2, (s * R) ** 2), E(h - (h3 - h), k - (k3 - k), sum(R * R for _ in range(s * s))),
             wrong=[(E(h3, k3, (s * R) ** 2), f"Shifts the circle the wrong way. The sign inside the parentheses is the opposite of the center's coordinate."), (E(h2, k2, s * R * R), f"Multiplies the squared radius by {s}. A radius {s} times as long makes $r^2$ {s * s} times as great."), (E(h2, k2, s * R), "Uses the radius where the equation needs the radius squared."), (E(h3, k3, s * R * R), "Shifts the wrong way and scales $r^2$ as if it were $r$.")],
             step=f"The center moves from $({h}, {k})$ to $({h2}, {k2})$, and the radius goes from {R} to {s * R}.", trap="The number on the right is the radius squared.", full=f"With center $({h2}, {k2})$ and radius {s * R}, the equation is {E(h2, k2, (s * R) ** 2)}.", how="Moved the center and scaled the radius, then rebuilt both from the first equation.")


# ---- area and volume ----
@sat(f"{GEO}.area_volume", 2, "go from surface area to volume")
def cube_from_its_faces(r):
    s = r.randrange(3, 16)
    back = r.random() < .5
    if back:
        st, key, chk = f"A cube has a volume of {s**3:,} cubic centimeters. What is the surface area, in square centimeters, of the cube?", 6 * s * s, sum(only(e for e in range(1, 60) if e**3 == s**3) ** 2 for _ in range(6))
    else:
        st, key, chk = f"A cube has a surface area of {6 * s * s:,} square centimeters. What is the volume, in cubic centimeters, of the cube?", s**3, only(e for e in range(1, 60) if 6 * e * e == 6 * s * s) ** 3
    return Q(st, key, chk, kind="number", step=f"Find the length of an edge first: {s} centimeters.", trap="A cube has 6 faces, and each one is a square." if not back else "The edge is the cube root of the volume, not the square root.", full=(f"$\\sqrt[3]{{{num(s**3)}}} = {s}$, and $6 \\times {s}^2 = {num(6 * s * s)}$." if back else f"One face is ${num(6 * s * s)} \\div 6 = {s * s}$, so an edge is {s}. The volume is ${s}^3 = {num(s**3)}$."), how="Found the edge, then searched for it among whole numbers.")


@sat(f"{GEO}.area_volume", 3, "write an area as a function of a length")
def border_around_a_square(r):
    w, out = r.randrange(2, 13), r.random() < .5
    thing, edge, unit = r.choice([("photo", "frame", "inches"), ("garden", "walkway", "feet"), ("tile", "border", "centimeters")])
    if thing != "garden" and w > 6:
        return None
    e = lambda a, b=0, sq=True: f"$f(x) = ({lin(a, b)})^2$" if b else f"$f(x) = {poly([a, 0, 0])}$"  # noqa: E731
    g = lambda x: (x + w + w) * (w + x + w)  # noqa: E731
    opts = [(e(1, 2 * w), lambda x: (x + 2 * w) ** 2, ""), (e(1, w), lambda x: (x + w) ** 2, f"Adds the {edge} to only one end of each side."), (f"$f(x) = x^2 + {4 * w * w}$", lambda x: x * x + 4 * w * w, "Squares the two parts separately. $(a + b)^2$ is not $a^2 + b^2$."), (e(1, 4 * w), lambda x: (x + 4 * w) ** 2, "Adds the width on all four sides to one side length."), (f"$f(x) = x^2 + {4 * w}x$", lambda x: x * x + 4 * w * x, "Leaves out the four corners.")]
    return Q(f"A square {thing} has sides of length $x$ {unit}. A {edge} that is {w} {unit} wide goes all the way around the outside of the {thing}. The function $f$ gives the total area, in square {unit}, of the {thing} and the {edge} together. Which equation defines $f$?", opts[0][0], only(t for t, h, _ in opts if all(h(x) == g(x) for x in (1, 2, 5))), wrong=[(t, why) for t, _, why in opts[1:]],
             step=f"The {edge} adds {w} {unit} at both ends, so each side of the large square is $x + {2 * w}$.", trap="A border adds its width twice to each side length.", full=f"The area of the large square is $(x + {2 * w})^2$.", how="Built the side length, then compared every choice at three sizes.")


@sat(f"{GEO}.area_volume", 2, "find a height from a volume")
def height_from_a_volume(r):
    a, b, h = r.randrange(4, 30), r.randrange(4, 30), r.randrange(2, 25)
    cyl = r.random() < .5
    if cyl:
        R = r.randrange(2, 11)
        st, key, chk = f"A right circular cylinder has a volume of ${num(R * R * h)}\\pi$ cubic inches and a base with a diameter of {2 * R} inches. What is the height, in inches, of the cylinder?", h, only(t for t in range(1, 60) if R * R * t == R * R * h)
        step, full, trap = f"The radius is {R}, so the area of the base is ${R * R}\\pi$.", f"${num(R * R * h)}\\pi \\div {R * R}\\pi = {h}$.", "The question gives the diameter. The formula uses the radius."
    else:
        if a == b:
            return None
        st, key, chk = f"A storage tank is a right rectangular prism. Its base is {max(a, b)} feet long and {min(a, b)} feet wide, and it holds {a * b * h:,} cubic feet when it is full. What is the height, in feet, of the tank?", h, only(t for t in range(1, 60) if a * b * t == a * b * h)
        step, full, trap = f"The area of the base is {max(a, b)} × {min(a, b)} = {a * b}.", f"{a * b * h:,} ÷ {a * b} = {h}.", "Divide the volume by the area of the base, not by one side."
    return Q(st, key, chk, kind="number", step=step, trap=trap, full=full + f" The height is {h} {'inches' if cyl else 'feet'}.", how="Divided, then tried every whole number height.")
