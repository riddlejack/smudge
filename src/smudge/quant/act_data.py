"""ACT Math templates: geometry, statistics and probability, and the multi-step essential skills."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from itertools import combinations, permutations
from math import comb, factorial, gcd, isqrt, radians, sin

from smudge.quant.kit import Q, dec, fr, m, num, only, people, signed, template, usd

act = partial(template, "act")
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731
_pi = lambda v: f"${num(v)}\\pi$"  # noqa: E731


# ---- geometry ----
@act("math.geometry.triangles", 1, "the longest side is across from the largest angle")
def sides_in_order(r):
    a, b = r.randrange(25, 100), r.randrange(25, 100)
    c_ = 180 - a - b
    if len({a, b, c_}) < 3 or c_ < 20:
        return None
    ang = {"A": a, "B": b, "C": c_}
    opp = {"A": "BC", "B": "AC", "C": "AB"}
    L = lambda ks: "$" + "$, $".join(f"\\overline{{{opp[k]}}}" for k in ks) + "$"  # noqa: E731
    up = sorted(ang, key=ang.get)
    by_len = sorted(ang, key=lambda k: sin(radians(ang[k])))
    return Q(f"In $\\triangle ABC$, the measure of $\\angle A$ is {a}° and the measure of $\\angle B$ is {b}°. Which of the following lists the sides in order from shortest to longest?", L(up), L(by_len), wrong=[(L(up[::-1]), "This goes from longest to shortest."), (L([up[0], up[2], up[1]]), "Swaps the two longer sides."), (L([up[1], up[0], up[2]]), "Swaps the two shorter sides."), (L([up[2], up[0], up[1]]), "Puts the longest side first.")],
             step=f"The third angle is 180° − {a}° − {b}° = {c_}°.", trap="A side is across from the angle whose letter is not in its name.", full="In order, the angles are " + ', '.join(f'$\\angle {k}$ ({ang[k]}°)' for k in up) + f". The sides across from them, in the same order, are {L(up)}.", how="Ordered the angles, then compared the sides with the law of sines.")


@act("math.geometry.trig", 4, "law of cosines with the formula given")
def third_side(r):
    a, b, C = r.randrange(3, 16), r.randrange(3, 16), r.choice([60, 120])
    if a == b:
        return None
    s = 1 if C == 120 else -1
    c2 = a * a + b * b + s * a * b
    R = lambda v: f"${isqrt(v)}$" if isqrt(v) ** 2 == v else f"$\\sqrt{{{v}}}$"  # noqa: E731
    # coordinates: C at 0, one side along x, the other at angle C, so x = a cos C and y^2 = 3a^2/4
    dx = F(b) - F(a, 2) * (1 if C == 60 else -1)
    chk = dx * dx + F(3 * a * a, 4)
    return Q(f"In $\\triangle ABC$, $AC = {b}$ inches, $BC = {a}$ inches, and the measure of $\\angle C$ is {C}°. What is the length, in inches, of $\\overline{{AB}}$?\n\n(Note: For a triangle with sides of length $a$, $b$, and $c$ that are opposite angles $A$, $B$, and $C$, respectively, $c^2 = a^2 + b^2 - 2ab\\cos C$.)", R(c2), R(int(chk)), wrong=[(R(a * a + b * b - s * a * b), f"Has the wrong sign on $\\cos {C}°$."), (R(a * a + b * b), "Uses the Pythagorean theorem, but the triangle has no right angle."), (R(a * a + b * b + 2 * s * a * b) if s > 0 else None, f"Leaves out the $\\frac{{1}}{{2}}$ in $\\cos {C}°$."), (f"${c2}$", "Does not take the square root.")],
             step=f"$\\cos {C}° = {'-' if C == 120 else ''}\\frac{{1}}{{2}}$.", trap="Minus a negative is a plus." if C == 120 else "Work out the last term before you subtract it.", full=f"$c^2 = {a * a} + {b * b} - 2({a})({b})({'-' if C == 120 else ''}\\frac{{1}}{{2}}) = {c2}$, so $AB$ is {R(c2)} inches.", how="Used the formula, then placed the triangle on coordinates.")


@act("math.geometry.circles", 3, "read an ellipse from its equation")
def ellipse_facts(r):
    a, b = r.sample(range(2, 10), 2)
    h, k = r.choice([-1, 1]) * r.randrange(1, 8), r.choice([-1, 1]) * r.randrange(1, 8)
    ask = r.choice(["center", "major"])
    eq = f"\\frac{{(x {signed(-h)})^2}}{{{a * a}}} + \\frac{{(y {signed(-k)})^2}}{{{b * b}}} = 1"
    P = lambda x, y: f"$({x}, {y})$"  # noqa: E731
    big = max(a, b)
    if ask == "center":
        return Q(f"What is the center of the ellipse ${eq}$ in the standard $(x, y)$ coordinate plane?", P(h, k), P(*only((x, y) for x in range(-9, 10) for y in range(-9, 10) if x - h == 0 and y - k == 0)), wrong=[(P(-h, -k), "Copies the signs from the equation. The center has the opposite signs."), (P(a, b), "These are the distances from the center to the ellipse."), (P(k, h) if h != k else None, "Swaps the coordinates."), (P(-h, k), "Has the wrong sign on the $x$-coordinate.")],
                 step="The equation has the form $\\frac{(x - h)^2}{a^2} + \\frac{(y - k)^2}{b^2} = 1$, with center $(h, k)$.", trap="Inside the parentheses, the signs are the opposite of the center's.", full=f"$x {signed(-h)} = 0$ gives $x = {h}$, and $y {signed(-k)} = 0$ gives $y = {k}$.", how="Read the form, then solved for where both squares are 0.")
    ends = [x for x in range(-40, 41) if F((x - h) ** 2, a * a) == 1] if a == big else [y for y in range(-40, 41) if F((y - k) ** 2, b * b) == 1]
    return Q(f"What is the length, in coordinate units, of the major axis of the ellipse ${eq}$ in the standard $(x, y)$ coordinate plane?", 2 * big, max(ends) - min(ends), wrong=[(big, "This is half of the major axis."), (2 * min(a, b), "This is the length of the minor axis."), (big * big, "Uses the number in the equation without taking its square root."), (a + b, "Adds half of each axis."), (min(a, b), "This is half of the minor axis.")],
             step=f"The larger number under a square is {big * big}, and its square root is {big}.", trap=f"{big} is the distance from the center to an end. The axis goes across the whole ellipse.", full=f"The major axis is $2 \\times {big} = {2 * big}$ units long.", how="Used the equation, then found the two ends of the axis.")


@act("math.geometry.circles", 3, "a polygon drawn inside a circle")
def shape_in_a_circle(r):
    R, shape = r.randrange(3, 21), r.choice(["hexagon", "square"])
    if shape == "hexagon":
        return Q(f"A regular hexagon is inscribed in a circle that has a radius of {R} centimeters. How much longer, in centimeters, is the circumference of the circle than the perimeter of the hexagon?", f"${2 * R}\\pi - {6 * R}$", f"${sum((R, R))}\\pi - {sum([R] * 6)}$", wrong=[(f"${R}\\pi - {6 * R}$", "Uses $\\pi r$ for the circumference."), (f"${2 * R}\\pi - {12 * R}$", "Uses the diameter as the side of the hexagon."), (f"${R * R}\\pi - {6 * R}$", "Uses the area of the circle."), (f"${2 * R}\\pi - {3 * R}$", "Uses half of the radius as the side of the hexagon.")],
                 step="Lines from the center to the corners cut the hexagon into 6 equilateral triangles, so each side equals the radius.", trap="The side of an inscribed regular hexagon is the radius, not the diameter.", full=f"The perimeter is $6 \\times {R} = {6 * R}$ and the circumference is ${2 * R}\\pi$. The difference is ${2 * R}\\pi - {6 * R}$.", how="Used the six triangles, then added the sides one by one.")
    return Q(f"A square is inscribed in a circle that has a radius of {R} centimeters. What is the area, in square centimeters, of the region that is inside the circle and outside the square?", f"${R * R}\\pi - {2 * R * R}$", f"${R * R}\\pi - {F((2 * R) ** 2, 2)}$", wrong=[(f"${R * R}\\pi - {4 * R * R}$", "Uses the diameter as the side of the square. It is the diagonal."), (f"${R * R}\\pi - {R * R}$", "Uses the radius as the side of the square."), (f"${2 * R}\\pi - {2 * R * R}$", "Uses the circumference instead of the area of the circle."), (f"${4 * R * R}\\pi - {2 * R * R}$", "Uses the diameter as the radius of the circle.")],
             step=f"The diagonal of the square is the diameter, {2 * R}.", trap="The diameter goes from corner to corner, not from side to side.", full=f"The square is made of 4 right triangles with legs of {R}, so its area is $4 \\times \\frac{{1}}{{2}} \\times {R} \\times {R} = {2 * R * R}$. The circle's area is ${R * R}\\pi$.", how="Used four triangles, then half the square of the diagonal.")


@act("math.geometry.area_volume", 1, "area of a trapezoid")
def trapezoid_area(r):
    a, b, h = r.randrange(5, 14), r.randrange(16, 28), r.randrange(4, 13)
    A = F((a + b) * h, 2)
    if not WHOLE(A):
        return None
    off = r.randrange(1, b - a)
    return Q("In the trapezoid shown, lengths are in inches. What is the area, in square inches, of the trapezoid?", A, a * h + F(off * h, 2) + F((b - a - off) * h, 2), ok=WHOLE, wrong=[((a + b) * h, "Leaves out the half."), (a * b, "Multiplies the two parallel sides."), (b * h, "Treats the shape as a rectangle on the longer side."), (a * h, "Counts only the rectangle in the middle."), (F(b * h, 2), "Uses the formula for a triangle."), (a + b + h, "Adds the lengths.")],
             figure={"kind": "geometry", "points": {"A": [0, 0], "B": [b, 0], "C": [off + a, h], "D": [off, h], "E": [off, 0]}, "polygons": [{"points": ["A", "B", "C", "D"], "fill": "quiet"}], "segments": [{"ends": ["A", "B"], "label": str(b)}, {"ends": ["D", "C"], "label": str(a)}, {"ends": ["D", "E"], "label": str(h), "dash": True}], "angles": [{"at": "E", "from": "D", "to": "B", "right": True}], "marks": [{"point": p, "label": False} for p in "ABCDE"]},
             step="The area is half the sum of the parallel sides, times the height.", trap="The height is the distance straight across, at a right angle to the parallel sides.", full=f"$\\frac{{1}}{{2}}({a} + {b})({h}) = {num(A)}$.", how="Used the formula, then added a rectangle and two triangles.")


@act("math.geometry.area_volume", 3, "a cone cut from a cylinder")
def cone_inside_a_cylinder(r):
    R, h = r.randrange(2, 10), r.randrange(3, 16)
    V = F(R * R * h)
    key = V * F(2, 3)
    if not WHOLE(key):
        return None
    return Q(f"A solid right circular cylinder has a radius of {R} inches and a height of {h} inches. A right circular cone with the same base and the same height is cut out of it. What is the volume, in cubic inches, of the part that is left?", key, V - F(1, 3) * R * R * h, show=_pi, ok=WHOLE, wrong=[(V / 3, "This is the volume of the cone that was removed."), (V, "This is the volume of the whole cylinder."), (V / 2, "Treats the cone as half of the cylinder. It is one third."), (V * 4 / 3, "Adds the cone instead of taking it away."), (F(4 * R * R * h) * F(2, 3), "Uses the diameter as the radius.")],
             step="A cone is one third of the cylinder with the same base and height, so two thirds is left.", trap="The question asks for what is left, not for the cone.", full=f"The cylinder is $\\pi({R})^2({h}) = {num(V)}\\pi$. Two thirds of that is {_pi(key)}.", how="Took two thirds, then subtracted the cone.")


@act("math.geometry.area_volume", 2, "surface area of a box")
def box_wrap(r):
    a, b, c_ = r.sample(range(2, 14), 3)
    S = 2 * (a * b + b * c_ + a * c_)
    return Q(f"A closed box is a right rectangular prism that is {max(a, b)} inches long, {min(a, b)} inches wide, and {c_} inches high. What is the total surface area, in square inches, of the box?", S, sum(x * y for x, y in ((a, b), (a, b), (b, c_), (b, c_), (a, c_), (a, c_))), wrong=[(S // 2, "Counts only 3 of the 6 faces."), (a * b * c_, "This is the volume, in cubic inches."), (S - a * b, "Leaves out the top. The box is closed."), (4 * (a + b + c_), "Adds the lengths of the 12 edges."), (2 * c_ * (a + b), "Leaves out the top and the bottom.")],
             step="A box has 3 pairs of matching faces.", trap="Each different face appears twice.", full=f"$2({a} \\times {b}) + 2({b} \\times {c_}) + 2({a} \\times {c_}) = {2 * a * b} + {2 * b * c_} + {2 * a * c_} = {num(S)}$.", how="Used the formula, then added the six faces.")


# ---- statistics and probability ----
@act("math.statistics.probability", 2, "add probabilities of events that cannot happen together")
def either_of_two(r):
    n = r.choice([24, 30, 36, 40, 42, 45, 48])
    a, b = r.sample([3, 4, 5, 6, 7, 9], 2)
    xs, ys = [t for t in range(1, n + 1) if t % a == 0], [t for t in range(1, n + 1) if t % b == 0]
    both = [t for t in xs if t in ys]
    u = len(set(xs) | set(ys))
    if not both or a % b == 0 or b % a == 0 or gcd(u, n) == n:
        return None
    return Q(f"The whole numbers from 1 through {n} are written on {n} cards, one number on each card. One card is drawn at random. What is the probability that its number is a multiple of {a} or a multiple of {b}?", F(u, n), F(sum(1 for t in range(1, n + 1) if t % a == 0 or t % b == 0), n), show=m, shuffle=True, wrong=[(F(len(xs) + len(ys), n), f"Counts {', '.join(map(str, both))} twice."), (F(len(both), n), "This is the probability of a multiple of both."), (F(len(xs), n), f"Counts only the multiples of {a}."), (F(u - len(both), n), "Leaves out the numbers that are multiples of both."), (1 - F(u, n), "This is the probability that it is a multiple of neither.")],
             step=f"There are {len(xs)} multiples of {a} and {len(ys)} multiples of {b}, and {len(both)} of them {'is' if len(both) == 1 else 'are'} on both lists.", trap="Numbers on both lists must be counted once, not twice.", full=f"{len(xs)} + {len(ys)} − {len(both)} = {u} cards, out of {n}. The probability is {m(F(u, n))}.", how="Added and removed the overlap, then checked all the cards.")


@act("math.statistics.probability", 1, "read a Venn diagram")
def outside_one_circle(r):
    k = [r.randrange(3, 20) for _ in range(4)]  # 0 only, 1 only, both, none
    A, B, who = r.choice([("Piano", "Guitar", "students in a music school"), ("Tea", "Coffee", "guests at a breakfast"), ("Soccer", "Tennis", "campers")])
    if len(set(k)) < 4:
        return None
    v = {"Piano": "play the piano", "Tea": "drank tea", "Soccer": "play soccer"}[A]
    neg = {"Piano": "do **not** play the piano", "Tea": "did **not** drink tea", "Soccer": "do **not** play soccer"}[A]
    tot = sum(k)
    return Q(f"The Venn diagram shows how many of the {tot} {who} {v}, {v.replace('the piano', 'the guitar').replace('tea', 'coffee').replace('soccer', 'tennis')}, both, or neither. How many of them {neg}?", k[1] + k[3], tot - k[0] - k[2], wrong=[(k[1], f"Leaves out the {k[3]} outside both circles."), (k[3], "Counts only those outside both circles."), (k[0] + k[2], "This is the number who do."), (k[0], f"Counts only those in the {A} circle alone."), (k[1] + k[2] + k[3], "Counts the overlap, which is part of both circles."), (k[1] + k[2], f"This is everyone in the {B} circle.")],
             figure={"kind": "venn", "sets": [{"label": A}, {"label": B}], "regions": {"0": k[0], "1": k[1], "01": k[2], "none": k[3]}},
             step=f"Count everyone outside the {A} circle.", trap="The number outside both circles counts too.", full=f"{k[1]} are in {B} only, and {k[3]} are in neither: {k[1]} + {k[3]} = {k[1] + k[3]}.", how="Added the regions outside, then subtracted the circle from the total.")


@act("math.statistics.counting", 2, "choose a group when order does not matter")
def pick_a_team(r):
    n, k = r.randrange(6, 13), r.choice([2, 3])
    who, what = r.choice([("players", "captains"), ("volunteers", "team leaders"), ("students", "class representatives")])
    key = comb(n, k)
    return Q(f"In how many different ways can {k} {what} be chosen from a group of {n} {who} if the {k} {what} have equal roles?", key, sum(1 for _ in combinations(range(n), k)), wrong=[(key * factorial(k), "Counts the same group again for each order of its members."), (n * k, "Multiplies the two numbers."), (n**k, "Lets the same person be chosen more than once."), (comb(n - 1, k), f"Chooses from {n - 1} instead of {n}."), (comb(n, k) - n if key > n + 5 else None, "Takes away one choice for each person, but nothing has to be removed."), (n + k, "Adds the two numbers.")],
             step=f"Order does not matter, so divide the ordered choices by {factorial(k)}.", trap="Choosing Ana and Ben is the same as choosing Ben and Ana.", full="$" + ' \\times '.join(str(n - i) for i in range(k)) + f" = {num(key * factorial(k))}$ ordered choices, and ${num(key * factorial(k))} \\div {factorial(k)} = {key}$.", how="Used the formula, then listed every group.")


@act("math.statistics.counting", 3, "arrange letters when some repeat")
def letters_that_repeat(r):
    w = r.choice(["LEVEL", "SEEDS", "PAPER", "TOTAL", "ERROR", "SEVEN", "APPLE", "GEESE", "LLAMA", "BOOKS", "TEETH", "NINTH", "ADDED", "MAMMA", "PUPPY", "RADAR", "HELLO", "EERIE", "DATA", "NOON", "SEEN", "PEEP", "EASE"])
    n = len(w)
    reps = [w.count(x) for x in dict.fromkeys(w) if w.count(x) > 1]
    d = 1
    for t in reps:
        d *= factorial(t)
    key = factorial(n) // d
    names = ", ".join(f"{x} appears {w.count(x)} times" for x in dict.fromkeys(w) if w.count(x) > 1)
    return Q(f"How many different arrangements can be made by using all the letters of the word {w}?", key, len(set(permutations(w))), wrong=[(factorial(n), "Counts arrangements that look the same as different ones."), (factorial(n) // sum(reps) if factorial(n) % sum(reps) == 0 else None, "Divides by how many letters repeat, not by the number of ways to order them."), (n * n, f"Multiplies {n} by itself."), (factorial(len(set(w))), "Uses each different letter only once."), (factorial(n) - d, "Subtracts the repeats instead of dividing."), (n**len(set(w)) if n**len(set(w)) < 5000 else None, "Lets each letter be used any number of times.")],
             step=f"Start with {n}! = {factorial(n)}, and then divide for the repeated letters.", trap="Swapping two equal letters does not make a new arrangement.", full=f"{names}. So the count is {factorial(n)} ÷ {d} = {key}.", how="Used factorials, then listed every arrangement and removed the copies.")


# ---- essential skills ----
@act("math.essential.rates_percents", 3, "two parts of a trip at different speeds")
def whole_trip_speed(r):
    d, u, v = r.choice([60, 80, 90, 100, 120, 150, 180]), r.choice([20, 30, 40, 45, 50, 60]), r.choice([20, 30, 40, 45, 60, 75, 90])
    t1, t2 = F(d, u), F(d, v)
    k = F(2 * d) / (t1 + t2)
    if u == v or not WHOLE(k) or (t1 * 4).denominator != 1 or (t2 * 4).denominator != 1:
        return None
    who, pro, _ = people(r)[0]
    return Q(f"{who} drove {d} miles from home to a lake at an average speed of {u} miles per hour and returned along the same route at an average speed of {v} miles per hour. What was {'his' if pro == 'he' else 'her'} average speed, in miles per hour, for the whole trip?", k, only(s for s in range(1, 100) if F(2 * d, s) == t1 + t2), wrong=[(F(u + v, 2), "Averages the two speeds. More time is spent at the lower speed, so it counts for more."), (min(u, v), "This is the lower of the two speeds."), (F(d) / (t1 + t2), "Uses the distance one way with the time for both ways."), (abs(u - v), "Subtracts the two speeds."), (max(u, v), "This is the higher of the two speeds.")], ok=lambda x: (F(x) * 2).denominator == 1, show=dec,
             step="Average speed is the total distance divided by the total time.", trap="The average of the two speeds is right only when the two times are equal.", full=f"The two times, in hours, are {dec(t1)} and {dec(t2)}, which add to {dec(t1 + t2)}. Then {2 * d} ÷ {dec(t1 + t2)} = {num(k)}.", how="Found the total time, then tried every whole number speed.")


@act("math.essential.proportions", 1, "split a total in a given ratio")
def share_in_a_ratio(r):
    a, b, c_ = r.sample(range(1, 9), 3)
    k = r.randrange(4, 21)
    if gcd(gcd(a, b), c_) > 1:
        return None
    T = k * (a + b + c_)
    parts = sorted((a, b, c_))
    ask = r.choice(["least", "greatest"])
    p = parts[0] if ask == "least" else parts[2]
    what = r.choice(["Three partners share a profit of \\${T} in the ratio {a}:{b}:{c}. How many dollars does the partner with the {ask} share receive?", "A rope {T} inches long is cut into 3 pieces with lengths in the ratio {a}:{b}:{c}. How many inches long is the {w} piece?"])
    return Q(what.format(T=f"{T:,}", a=a, b=b, c=c_, ask=ask, w="shortest" if ask == "least" else "longest"), k * p, only(p * t for t in range(1, 60) if t * (a + b + c_) == T), wrong=[(k, "This is the size of one part of the ratio."), (k * parts[1], "This is the middle share."), (k * (parts[2] if ask == "least" else parts[0]), f"This is the {'greatest' if ask == 'least' else 'least'} share."), (F(T, 3) if WHOLE(F(T, 3)) else None, "Splits the total into 3 equal shares."), (F(T, p) if WHOLE(F(T, p)) else None, f"Divides the total by {p} instead of by all the parts.")],
             step=f"The ratio has {a} + {b} + {c_} = {a + b + c_} equal parts.", trap="Divide by the total number of parts, not by 3.", full=f"{T:,} ÷ {a + b + c_} = {k} for each part, and {p} × {k} = {k * p}.", how="Found one part, then searched for the size that gives the total.")


@act("math.essential.proportions", 3, "a ratio with two different units")
def mixing_with_units(r):
    a, b, g = r.randrange(1, 6), r.choice([20, 24, 28, 32, 36, 40, 48]), r.randrange(2, 8)
    k = F(16 * g * a, b)
    if gcd(a, b) > 1 or (k * 4).denominator != 1 or k == a:
        return None
    x = r.choice(["plant food", "floor cleaner", "lemon concentrate"])
    return Q(f"The directions on a bottle of {x} say to mix it with water in a ratio of {a} part{'s' if a > 1 else ''} {x} to {b} parts water. How many **cups** of {x} should be mixed with {g} gallons of water? (Note: 4 cups = 1 quart, and 4 quarts = 1 gallon.)", k, only(F(t, 4) for t in range(1, 400) if F(t, 4) * b == 16 * g * a), show=dec, ok=lambda v: (F(v) * 100).denominator == 1, wrong=[(F(4 * g * a, b), "Uses 4 cups to a gallon. There are 4 cups in a quart and 16 in a gallon."), (F(g * a, b), "This is the number of gallons, not cups."), (F(16 * g * a, a + b), "Uses the water as the whole mixture. The ratio compares the two parts."), (F(16 * g), "This is the number of cups of water."), (F(8 * g * a, b), "Uses 8 cups to a gallon."), (F(16 * g, b) if a > 1 else F(32 * g, b), "Leaves out the first number of the ratio." if a > 1 else "Uses 32 cups to a gallon.")],
             step=f"Change the water to cups first: {g} × 16 = {16 * g} cups.", trap="The answer is in cups, and the water is given in gallons.", full=f"$\\frac{{{a}}}{{{b}}} \\times {16 * g} = {dec(k)}$ cups.", how="Changed the units and scaled, then tried every quarter cup.")


@act("math.essential.average_median", 3, "how one new value moves an average")
def average_after_a_change(r):
    n, A, d = r.randrange(4, 12), r.randrange(60, 90), r.choice([1, 2, 3])
    up = r.random() < .6
    B = A + (d if up else -d)
    x = (n + 1) * B - n * A
    if not 20 < x <= 100:
        return None
    what = r.choice([("The average of {n} quiz scores is {A}. After one more quiz, the average of all {k} scores is {B}. What was the score on the last quiz?"), ("A store sold an average of {A} sandwiches a day for {n} days. After the next day, the average for all {k} days was {B}. How many sandwiches did the store sell on that next day?")])
    return Q(what.format(n=n, A=A, B=B, k=n + 1), x, only(t for t in range(0, 200) if F(n * A + t, n + 1) == B), wrong=[(2 * B - A, "Averages the two averages, as if the first one stood for a single value."), (B, "A new value equal to the new average would not be enough to move it that far."), (B + n if up else B - n, f"Moves the average by 1 for each of the {n} earlier values, but the change is {d}.") if d > 1 else (None, ""), (A + (n + 1) * d + d if up else A - (n + 1) * d - d, "Counts one value too many."), (n * d, "This is the total change, not the new value."), (A, "This would leave the average the same.")],
             step=f"Work with totals: {n} × {A} = {n * A} before, and {n + 1} × {B} = {(n + 1) * B} after.", trap="An average is not a value you can average again. Use totals.", full=f"{(n + 1) * B} − {n * A} = {x}.", how="Subtracted the totals, then tried every whole number.")


@act("math.essential.measurement", 2, "area, then cost, with leftover")
def tiles_for_a_floor(r):
    W, L, s = r.randrange(6, 21), r.randrange(8, 25), r.choice([6, 9, 18])
    W, L = min(W, L), max(W, L)
    if W == L or (W * 12) % s or (L * 12) % s:
        return None
    n = W * 12 // s * (L * 12 // s)
    if n > 1500:
        return None
    return Q(f"A rectangular floor is {L} feet long and {W} feet wide. It will be covered with square tiles that are {s} inches on each side, with no gaps or overlaps. How many tiles are needed?", n, F(W * L * 144, s * s), wrong=[(W * L, "This is the area in square feet, as if each tile covered 1 square foot."), (F(W * L * 12, s), "Converts only one of the two dimensions of a tile."), (F(W * L, s), "Divides square feet by inches."), (F(2 * (W + L) * 12, s), "Finds the tiles needed around the edge."), (F(W * L * 144, s), f"Divides by {s} once. Each tile covers {s} × {s} square inches.")], ok=WHOLE,
             step=f"Count the tiles along each side: {L * 12} ÷ {s} = {L * 12 // s} and {W * 12} ÷ {s} = {W * 12 // s}.", trap="Use the same unit for the floor and the tiles. A foot is 12 inches.", full=f"{L * 12 // s} × {W * 12 // s} = {n:,}.", how="Counted rows and columns, then divided the areas in square inches.")


@act("math.essential.measurement", 3, "a rise in water level shows a volume")
def water_level_rises(r):
    a, b, h, rise = r.randrange(8, 31), r.randrange(6, 21), r.randrange(10, 25), r.choice([1, 2, 3, F(1, 2), F(3, 2)])
    n = r.choice([4, 5, 6, 8, 10, 12])
    V = a * b * rise
    k = F(V) / n
    if a <= b or not WHOLE(k) or h > 20:
        return None
    return Q(f"A fish tank is a right rectangular prism with a base that is {a} inches long and {b} inches wide. The water in the tank is {h} inches deep. When {n} identical stones are placed in the tank, all of them under water, the water level rises {dec(rise)} inch{'es' if rise > 1 else ''}. What is the volume, in cubic inches, of 1 stone?", k, F(a * b * (h + F(rise)) - a * b * h, n), wrong=[(V, f"This is the volume of all {n} stones."), (F(a * b * h, n), "Uses the depth of the water instead of the rise."), (F(a * b, n), "Uses the area of the base without the rise."), (F(a * b * (h + F(rise)), n), "Uses the new depth of the water."), (a * b * rise * n, f"Multiplies by {n} instead of dividing.")], ok=WHOLE,
             step=f"The stones push up a layer of water that is {a} by {b} by {dec(rise)}, in inches.", trap="The depth of the water does not matter. Only the rise does.", full=f"{a} × {b} × {dec(rise)} = {dec(V)} cubic inches for all {n} stones, and {dec(V)} ÷ {n} = {dec(k)}.", how="Found the volume of the layer, then shared it.")


@act("math.essential.measurement", 3, "work back from cost to a dimension")
def fence_from_a_budget(r):
    w, k, p = r.randrange(8, 31), r.choice([2, 3]), r.choice([6, 8, 9, 12, 14, 15])
    P = 2 * (w + k * w)
    A = w * k * w
    return Q(f"A rectangular garden is {'twice' if k == 2 else '3 times'} as long as it is wide. A fence around the whole garden costs {usd(p)} per foot, and the total cost of the fence is {usd(P * p)}. What is the area, in square feet, of the garden?", A, only(t * k * t for t in range(1, 100) if 2 * (t + k * t) * p == P * p), wrong=[(P, "This is the perimeter, in feet."), (w * w, "Uses the width for both sides."), (k * w * k * w, "Uses the length for both sides."), (F(P * P, 16), "Finds the area of a square with this perimeter."), (k * w, "This is the length, in feet.")], ok=WHOLE,
             step=f"The fence is {usd(P * p)} ÷ {usd(p)} = {P} feet long.", trap=f"The perimeter has two lengths and two widths, which is {2 + 2 * k} widths.", full=f"{P} ÷ {2 + 2 * k} = {w} feet wide, so the garden is {k * w} feet long. Its area is {w} × {k * w} = {A:,}.", how="Worked back step by step, then tried every whole number width.")


@act("math.essential.number_forms", 2, "count whole numbers between two fractions")
def integers_between(r):
    a, b, c_, d = r.randrange(11, 60), r.choice([2, 3, 4, 5, 6]), r.randrange(20, 99), r.choice([2, 3, 4, 5, 6])
    lo, hi = -F(a, b), F(c_, d)
    if WHOLE(lo) or WHOLE(hi) or gcd(a, b) > 1 or gcd(c_, d) > 1 or not 8 < hi - lo < 40:
        return None
    n1, n2 = a // b, c_ // d
    return Q(f"How many integers are between $-{fr(a, b)}$ and ${fr(c_, d)}$ on the real number line?", n1 + n2 + 1, sum(1 for t in range(-99, 100) if lo < t < hi), wrong=[(n1 + n2, "Leaves out 0."), (n1 + n2 + 2, "Rounds one of the ends away from 0, which counts an integer outside the interval."), (n1 + n2 + 3, "Rounds both ends away from 0, which counts two integers outside the interval."), (n2, "Counts only the positive integers."), (n2 - n1 if n2 > n1 else None, "Subtracts the two counts instead of adding them.")],
             step=f"$-{fr(a, b)}$ is between $-{n1 + 1}$ and $-{n1}$, and ${fr(c_, d)}$ is between {n2} and {n2 + 1}.", trap="Zero is an integer too.", full=f"There are {n1} negative integers, 0, and {n2} positive integers: {n1} + 1 + {n2} = {n1 + n2 + 1}.", how="Counted the two sides and 0, then checked each integer.")


@act("math.essential.number_forms", 2, "least common multiple in context")
def both_at_once(r):
    a, b = r.sample([6, 8, 9, 10, 12, 14, 15, 16, 18, 20, 24, 25, 30, 36, 40], 2)
    L = a * b // gcd(a, b)
    if L in (a, b) or gcd(a, b) == 1 or L > 240:
        return None
    ctx = r.choice(["One lighthouse flashes every {a} seconds, and another flashes every {b} seconds. They have just flashed at the same time. In how many seconds will they next flash at the same time?", "One bus leaves a station every {a} minutes, and another bus leaves the same station every {b} minutes. Both have just left at the same time. In how many minutes will they next leave at the same time?"])
    return Q(ctx.format(a=a, b=b), L, only([next(t for t in range(1, 5000) if t % a == 0 and t % b == 0)]), wrong=[(a * b, "This is a time when both happen, but not the first one."), (gcd(a, b), "This is the greatest common factor."), (a + b, "Adds the two times."), (2 * L if 2 * L != a * b else None, "This is the second time that both happen."), (abs(a - b), "Subtracts the two times."), (max(a, b), "Only one of the two happens then.")],
             step=f"Find the least number that is a multiple of both {a} and {b}.", trap="Multiplying the two numbers gives a common multiple, but not always the least one.", full=f"${a} \\times {b} \\div {gcd(a, b)} = {L}$, because {gcd(a, b)} is the greatest common factor.", how="Used the greatest common factor, then counted up to the first match.")


@act("math.essential.number_forms", 3, "find the whole from the part that is left")
def what_is_left_over(r):
    p, q = r.choice([(F(1, 4), F(1, 3)), (F(1, 3), F(1, 5)), (F(2, 5), F(1, 4)), (F(1, 2), F(1, 5)), (F(3, 8), F(1, 4)), (F(1, 6), F(3, 4)), (F(2, 7), F(1, 3)), (F(1, 3), F(3, 8)), (F(1, 6), F(1, 4)), (F(2, 5), F(3, 10))])
    rest = 1 - p - q
    n = r.randrange(2, 13) * (rest.numerator)
    T = n / rest
    if not WHOLE(T * p) or not WHOLE(T * q) or T > 400:
        return None
    who, a, b, c_ = r.choice([("A baker sold only 3 kinds of bread", "rye", "wheat", "corn"), ("A shelf holds only 3 kinds of books", "novels", "poetry", "histories"), ("A garden has only 3 kinds of flowers", "roses", "tulips", "daisies")])
    obj, verb = {"rye": ("loaves", "were"), "novels": ("books", "are"), "roses": ("flowers", "are")}[a]
    return Q(f"{who}. Of the {obj}, ${num(p)}$ {verb} {a}, ${num(q)}$ {verb} {b}, and the other {n} {verb} {c_}. How many {obj} {'did the baker sell' if a == 'rye' else 'are there'} in all?", T, only(t for t in range(1, 900) if p * t + q * t + n == t), ok=WHOLE, wrong=[(n / (p + q), f"Treats the {n} as the share of the first two kinds."), (T - n, f"Leaves out the {n}."), (n * (1 + p + q), f"Takes the fractions of {n} instead of the whole."), (T * p, f"This is the number of {a}."), (T * q, f"This is the number of {b}."), (n / (1 - p), "Leaves out the second fraction."), (n * (p.denominator + q.denominator), "Adds the denominators.")],
             step=f"The last kind is ${num(1)} - {num(p)} - {num(q)} = {num(rest)}$ of the whole.", trap=f"The {n} is a fraction of the whole. The whole is not {n}.", full=f"${num(rest)}$ of the total is {n}, so the total is ${n} \\div {num(rest)} = {num(T)}$.", how="Divided by the share that is left, then tried every whole number.")
