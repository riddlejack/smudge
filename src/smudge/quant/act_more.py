"""ACT Math templates: number and quantity, algebra, functions."""
from __future__ import annotations

from fractions import Fraction as F
from functools import partial
from math import cos, exp, log, radians, sin

from smudge.quant.kit import Q, dec, fr, lin, m, num, only, ordinal, par, poly, pw, root, signed, surd, template

act = partial(template, "act")
WHOLE = lambda v: F(v).denominator == 1  # noqa: E731
_mx = lambda rows: "\\begin{bmatrix} " + " \\\\ ".join(" & ".join(num(v) for v in row) for row in rows) + " \\end{bmatrix}"  # noqa: E731
_i = lambda a, b: ("$" + (num(a) if a or not b else "") + ("" if not b else (("+" if b > 0 else "-") if not a else (" + " if b > 0 else " - ")).lstrip("+") + ("" if abs(b) == 1 else num(abs(b))) + "i") + "$")  # noqa: E731
_txt = lambda pairs: [(m(v), w) for v, w in pairs if v is not None]  # noqa: E731  (as words, so a negative choice can stand beside a positive key)
_vec = lambda a, b: f"$\\langle {num(a)}, {num(b)} \\rangle$"  # noqa: E731


# ---- exponents and roots ----
@act("math.number.exponents", 2, "simplify radicals, then combine them")
def add_like_radicals(r):
    n, (a, b, c_) = r.choice([2, 3, 5, 6]), r.sample(range(2, 7), 3)
    plus = r.random() < .6
    k = a + b + c_ if plus else a + b - c_
    if k <= 1:
        return None
    s = lambda t: root(t * t * n)  # noqa: E731
    total = a * a * n + b * b * n + (1 if plus else -1) * c_ * c_ * n
    approx = (a * a * n) ** .5 + (b * b * n) ** .5 + (1 if plus else -1) * (c_ * c_ * n) ** .5
    show = lambda kk, nn: f"${surd(nn, kk)}$"  # noqa: E731
    return Q(f"${s(a)} + {s(b)} {'+' if plus else '-'} {s(c_)} =$ ?", show(k, n), show(round(approx / n**.5), n), wrong=[(f"${root(total)}$", "Adds the numbers under the radicals. $\\sqrt{x} + \\sqrt{y}$ is not $\\sqrt{x + y}$."), (show(k, 3 * n), "Adds the radicals after simplifying. Like radicals keep the same number inside."), (show(a * a + b * b + (1 if plus else -1) * c_ * c_, n), "Moves the square out of the radical without taking its root."), (show(a * b * c_, n), "Multiplies the numbers in front instead of combining them.")],
             step=f"Take the square factor out of each: ${surd(n, a)} + {surd(n, b)} {'+' if plus else '-'} {surd(n, c_)}$.", trap="Only radicals with the same number inside can be combined.", full=f"${a} + {b} {'+' if plus else '-'} {c_} = {k}$, so the result is {show(k, n)}.", how="Simplified each radical, then checked with decimal values.")


@act("math.number.exponents", 2, "negative and fractional exponents")
def negative_fraction_power(r):
    b, p, q = r.choice([(2, 2, 3), (2, 3, 2), (3, 2, 3), (3, 3, 2), (2, 3, 4), (4, 2, 3), (5, 2, 3), (2, 4, 3), (2, 3, 5), (2, 2, 5), (3, 1, 2), (5, 1, 2), (4, 1, 3), (3, 1, 4), (6, 1, 2), (4, 3, 2), (5, 3, 2)])
    n = b**q
    v = F(1, b**p)
    root_ = only(t for t in range(1, 50) if t**q == n)
    return Q(f"What is the value of ${n}^{{-\\frac{{{p}}}{{{q}}}}}$?", m(v), m(1 / F(root_) ** p), wrong=_txt([(F(-b**p), "Makes the answer negative. A negative exponent means 1 over the power."), (F(b**p), "Leaves out the negative sign in the exponent."), (F(-n * p, q) if F(n * p, q).denominator == 1 else None, "Multiplies by the exponent."), (F(1, b**p * b), "Counts the root one time too many."), (F(1, n * p), "Treats the exponent as a multiplier under 1."), (F(-1, b**p), "Turns the power over and also makes it negative.")]),
             step=f"Take the {'square' if q == 2 else 'cube' if q == 3 else ordinal(q)} root, raise it to the power {p}, and then put it under 1.", trap="A negative exponent does not make the value negative.", full=f"The {'square' if q == 2 else 'cube' if q == 3 else ordinal(q)} root of {n} is {b}, and ${b}^{p} = {b**p}$. The negative exponent gives ${num(v)}$.", how="Rewrote the base as a power, then worked from the root.")


@act("math.number.exponents", 1, "square root in a real formula")
def seconds_to_fall(r):
    t2 = r.randrange(2, 21)
    t = F(t2, 2)
    h = 16 * t * t
    return Q(f"The time, in seconds, that an object takes to fall to the ground is estimated by dividing its starting height, in feet, by 16 and then taking the square root of the quotient. According to this estimate, how many seconds does an object take to fall from a height of {dec(h)} feet?", t, only(F(k, 2) for k in range(1, 60) if 16 * F(k, 2) ** 2 == h), show=dec, ok=lambda v: (F(v) * 100).denominator == 1,
             wrong=[(h / 16, "Divides by 16 but does not take the square root."), (h / 32, "Takes half instead of the square root."), (4 * t, "Takes the square root without dividing by 16."), (t / 4 if (t * 25).denominator == 1 else None, "Takes the square root first and then divides by 16."), (16 * t, "Multiplies by 16 instead of dividing, and then takes the square root.")],
             step=f"Divide first: {dec(h)} ÷ 16 = {dec(h / 16)}.", trap="Follow the order in the sentence: divide, then take the square root.", full=f"$\\sqrt{{{dec(h / 16)}}} = {dec(t)}$.", how="Followed the steps, then checked by squaring back.")


# ---- complex numbers ----
@act("math.number.complex", 2, "powers of i repeat every four")
def power_of_i(r):
    n = r.randrange(9, 100)
    vals = ["$1$", "$i$", "$-1$", "$-i$"]
    z = 1
    for _ in range(n):
        z *= 1j
    back = {(1, 0): 0, (0, 1): 1, (-1, 0): 2, (0, -1): 3}[(round(z.real), round(z.imag))]
    why = {0: f"This is $i$ to a power that is a multiple of 4.", 1: "This is $i$ to a power that is 1 more than a multiple of 4.", 2: "This is $i$ to a power that is 2 more than a multiple of 4.", 3: "This is $i$ to a power that is 3 more than a multiple of 4."}
    return Q(f"For the imaginary unit $i$, where $i^2 = -1$, $i^{{{n}}} =$ ?", vals[n % 4], vals[back], wrong=[(vals[k], why[k]) for k in range(4) if k != n % 4],
             step=f"Divide the exponent by 4 and keep the remainder: {n} = 4 × {n // 4} + {n % 4}.", trap="Only the remainder matters, because $i^4 = 1$.", full=f"$i^{{{n}}} = (i^4)^{{{n // 4}}} \\cdot i^{n % 4} = {vals[n % 4].strip('$')}$.", how="Used the remainder, then multiplied by i again and again.")


@act("math.number.complex", 1, "square root of a negative number")
def root_of_a_negative(r):
    a, b = r.randrange(2, 13), r.randrange(2, 13)
    plus = r.random() < .5
    if a == b:
        return None
    return Q(f"Given $i = \\sqrt{{-1}}$, which of the following is equal to $\\sqrt{{{a * a}}} {'+' if plus else '-'} \\sqrt{{-{b * b}}}$?", _i(a, b if plus else -b), _i(only(k for k in range(1, 20) if k * k == a * a), (1 if plus else -1) * only(k for k in range(1, 20) if k * k == b * b)), wrong=[(_i(0, a + b if plus else a - b), "Gives both numbers an $i$. Only the root of the negative number has one."), (m(a - b if plus else a + b), "Treats the root of a negative number as a negative real number."), (_i(b, a if plus else -a), "Puts the $i$ on the wrong number."), (_i(a, -b if plus else b), "Has the wrong sign on the imaginary part."), (_i(a, b * b if plus else -b * b), "Does not take the square root of the second number.")],
             step=f"$\\sqrt{{-{b * b}}} = \\sqrt{{{b * b}}} \\cdot \\sqrt{{-1}} = {b}i$.", trap="The minus sign under the radical becomes an $i$. It does not become a minus sign in front.", full=f"$\\sqrt{{{a * a}}} = {a}$, so the value is {_i(a, b if plus else -b)}.", how="Took each root, then checked by squaring.")


@act("math.number.complex", 3, "square a complex number")
def complex_square(r):
    a, b = r.randrange(1, 9), r.choice([-1, 1]) * r.randrange(1, 8)
    if a == abs(b):
        return None
    z = (a * a - b * b, 2 * a * b)
    w = complex(a, b) ** 2
    return Q(f"Given that $i^2 = -1$, which of the following is equal to $({_i(a, b).strip('$')})^2$?", _i(*z), _i(round(w.real), round(w.imag)), wrong=[(m(a * a - b * b), "Leaves out the middle term, $2ab i$."), (_i(a * a + b * b, 2 * a * b), "Uses $i^2 = 1$ instead of $-1$."), (_i(a * a - b * b, a * b), "Counts the middle term once instead of twice."), (m(a * a + b * b), "This is the product with the conjugate, not the square."), (_i(a * a, b * b), "Squares each part separately.")],
             step=f"Write it as a product of two binomials and use $i^2 = -1$.", trap="$(a + bi)^2$ has a middle term, $2abi$.", full=f"${a * a} {signed(2 * a * b)}i + {b * b}i^2 = {a * a} {signed(2 * a * b)}i - {b * b}$, which is {_i(*z)}.", how="Multiplied by hand, then checked with complex arithmetic.")


@act("math.number.complex", 4, "divide by using the conjugate")
def divide_by_a_complex(r):
    c_, d = r.choice([(2, 1), (1, 2), (3, 1), (1, 3), (3, 2), (2, 3), (1, 1), (4, 1), (1, -2), (2, -1), (3, -2)])
    p, q = r.randrange(1, 6), r.choice([-1, 1]) * r.randrange(1, 6)
    a, b = p * c_ - q * d, p * d + q * c_
    n = c_ * c_ + d * d
    if a == 0 or b == 0:
        return None
    A, B = F(a * c_ + b * d, n), F(b * c_ - a * d, n)
    return Q(f"For $i^2 = -1$, which of the following is equal to ${fr(_i(a, b).strip('$'), _i(c_, d).strip('$'))}$?", _i(p, q), _i(A, B), wrong=[(_i(F(a, c_), F(b, d)), "Divides the real parts and the imaginary parts separately."), (_i(p, -q), "Has the wrong sign on the imaginary part."), (_i(n * p, n * q), f"Multiplies by the conjugate but does not divide by {n}."), (_i(a - c_, b - d), "Subtracts instead of dividing."), (_i(q, p), "Swaps the real and imaginary parts.")],
             step=f"Multiply the top and the bottom by the conjugate of the bottom, {_i(c_, -d)}.", trap="You cannot divide the real parts and the imaginary parts separately.", full=f"The bottom becomes {c_ * c_} + {d * d} = {n}, and the top becomes {_i(n * p, n * q)}. Dividing by {n} gives {_i(p, q)}.", how="Used the conjugate, then multiplied the answer back.")


# ---- matrices and vectors ----
@act("math.number.matrices_vectors", 1, "multiply a matrix by a number")
def scale_a_matrix(r):
    k, e = r.choice([-3, -2, 2, 3, 4, 5, 6]), [[r.randrange(-6, 8) for _ in range(2)] for _ in range(2)]
    flat = [v for row in e for v in row]
    if 0 in flat or len(set(map(abs, flat))) < 3:
        return None
    M = lambda f: f"${_mx([[f(i, j, e[i][j]) for j in range(2)] for i in range(2)])}$"  # noqa: E731
    return Q(f"Which of the following matrices is equal to ${k}{_mx(e)}$?", M(lambda i, j, v: k * v), M(lambda i, j, v: sum([v] * abs(k)) * (1 if k > 0 else -1)), wrong=[(M(lambda i, j, v: k + v), f"Adds {k} to each entry instead of multiplying."), (M(lambda i, j, v: k * v if i == 0 else v), "Multiplies only the top row."), (M(lambda i, j, v: k * v if i == j else v), "Multiplies only the entries on one diagonal."), (M(lambda i, j, v: k * e[j][i]), "Swaps the rows and the columns.")],
             step=f"Multiply every entry by ${k}$.", trap="The number multiplies all four entries, not only the first row.", full=f"The first entry is ${k} \\times {par(e[0][0])} = {k * e[0][0]}$, and the other three work the same way.", how="Multiplied each entry, then checked by repeated addition.")


@act("math.number.matrices_vectors", 2, "when two matrices can be multiplied")
def size_of_a_product(r):
    p, q, s = r.sample(range(2, 7), 3)
    T = lambda a, b: f"{a} rows and {b} columns"  # noqa: E731
    A, B = [[1] * q for _ in range(p)], [[1] * s for _ in range(q)]
    P = [[sum(A[i][k] * B[k][j] for k in range(q)) for j in range(s)] for i in range(p)]
    return Q(f"Matrix $A$ has {T(p, q)}. Matrix $B$ has {T(q, s)}. What is the size of the product matrix $AB$?", T(p, s), T(len(P), len(P[0])), wrong=[(T(q, q), "These are the two numbers that have to match. They do not give the size of the product."), (T(s, p), "Has the rows and the columns the wrong way around."), (T(p, q), "This is the size of $A$."), ("The product $AB$ is undefined.", f"$A$ has {q} columns and $B$ has {q} rows, so the product is defined.")],
             step="The product has the rows of the first matrix and the columns of the second.", trap="The number of columns of $A$ must equal the number of rows of $B$. That number drops out.", full=f"$({p} \\times {q})({q} \\times {s})$ gives a ${p} \\times {s}$ matrix: {T(p, s)}.", how="Matched the sizes, then multiplied two matrices of those sizes.")


@act("math.number.matrices_vectors", 2, "combine vectors by component")
def combine_vectors(r):
    a, b, c_, d = (r.choice([-1, 1]) * r.randrange(1, 9) for _ in range(4))
    k = r.choice([2, 3, 4])
    minus = r.random() < .5
    s = -1 if minus else 1
    key = (k * a + s * c_, k * b + s * d)
    P = [(k * a + s * c_, k * b + s * d)]
    chk = tuple(sum([u] * k) + s * v for u, v in ((a, c_), (b, d)))
    return Q(f"Given vectors $\\mathbf{{u}} = \\langle {a}, {b} \\rangle$ and $\\mathbf{{v}} = \\langle {c_}, {d} \\rangle$, what is ${k}\\mathbf{{u}} {'-' if minus else '+'} \\mathbf{{v}}$?", _vec(*P[0]), _vec(*chk), wrong=[(_vec(a + s * c_, b + s * d), f"Leaves out the {k}."), (_vec(k * (a + s * c_), k * (b + s * d)), f"Multiplies both vectors by {k}."), (_vec(k * a - s * c_, k * b - s * d), "Adds where it should subtract." if minus else "Subtracts where it should add."), (_vec(k * a + s * c_, b + s * d), f"Multiplies only the first component by {k}."), (_vec(k * a + s * d, k * b + s * c_), "Mixes the first and second components.")],
             step=f"Multiply both components of $\\mathbf{{u}}$ by {k}, and then {'subtract' if minus else 'add'} component by component.", trap=f"The {k} multiplies $\\mathbf{{u}}$ only, but both of its components.", full=f"${k}\\mathbf{{u}} = \\langle {k * a}, {k * b} \\rangle$, so the result is {_vec(*key)}.", how="Worked by component, then checked by adding the vector again and again.")


@act("math.number.matrices_vectors", 3, "length of a vector between two points")
def vector_length(r):
    a, b, h = r.choice([(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15), (4, 3, 5), (12, 5, 13)])
    x, y = r.randrange(-6, 7), r.randrange(-6, 7)
    sx, sy = r.choice([-1, 1]), r.choice([-1, 1])
    return Q(f"In the standard $(x, y)$ coordinate plane, vector $\\mathbf{{v}}$ starts at $({x}, {y})$ and ends at $({x + sx * a}, {y + sy * b})$. What is the magnitude of $\\mathbf{{v}}$?", h, only(t for t in range(1, 40) if t * t == a * a + b * b), wrong=[(a + b, "Adds the two components."), (h * h, "Leaves out the square root."), (abs(a - b), "Subtracts the two components."), (max(a, b), "Uses only the longer component."), (a * b, "Multiplies the two components.")],
             step=f"The components are the changes: ${sx * a}$ and ${sy * b}$.", trap="Find the components first by subtracting the starting point from the ending point.", full=f"$\\sqrt{{{a}^2 + {b}^2}} = \\sqrt{{{h * h}}} = {h}$.", how="Found the components, then searched for the length.")


# ---- algebra ----
@act("math.algebra.linear", 1, "solve an equation with a fraction")
def fraction_in_front(r):
    p, q = r.choice([(2, 3), (3, 4), (3, 5), (2, 5), (5, 6), (4, 5), (3, 8)])
    x, b = q * r.randrange(2, 9), r.choice([-1, 1]) * r.randrange(2, 12)
    rhs = F(p * x, q) + b
    if rhs <= 0:
        return None
    return Q(f"If ${fr(p, q)}x {signed(b)} = {num(rhs)}$, then $x =$ ?", x, only(t for t in range(-99, 100) if F(p * t, q) + b == rhs), ok=WHOLE, wrong=[((rhs - b) * F(p, q), f"Multiplies by ${fr(p, q)}$ instead of dividing by it."), ((rhs + b) * F(q, p), f"Moves the {abs(b)} with the wrong sign."), (rhs - b, f"Stops before dividing by ${fr(p, q)}$."), (rhs * F(q, p) - b, f"Divides the right side by the fraction but not the {abs(b)}."), (F(rhs - b, p), f"Divides by {p} but forgets to multiply by {q}."), ((rhs - b) * q, f"Multiplies by {q} but forgets to divide by {p}.")],
             step=f"{'Subtract' if b > 0 else 'Add'} {abs(b)} first: ${fr(p, q)}x = {num(rhs - b)}$.", trap=f"To undo ${fr(p, q)}$, multiply by ${fr(q, p)}$.", full=f"$x = {num(rhs - b)} \\times {fr(q, p)} = {x}$.", how="Solved it, then tried every whole number.")


@act("math.algebra.inequalities", 3, "an absolute value inequality is a distance")
def distance_from_a_center(r):
    c0, d, less = r.choice([-1, 1]) * r.randrange(1, 10), r.randrange(2, 12), r.random() < .6
    lo, hi = c0 - d, c0 + d
    if 0 in (lo, hi) or lo == -hi:
        return None
    I = lambda a, b: f"${a} < x < {b}$"  # noqa: E731,E741
    O = lambda a, b: f"$x < {a}$ or $x > {b}$"  # noqa: E731,E741
    K, W = (I, O) if less else (O, I)
    fit = [t for t in range(-60, 61) if (abs(t - c0) < d if less else abs(t - c0) > d)]
    edge = (min(fit) - 1, max(fit) + 1) if less else (max(t for t in fit if t < c0) + 1, min(t for t in fit if t > c0) - 1)
    return Q(f"Which of the following describes all real values of $x$ for which $|x {signed(-c0)}| {'<' if less else '>'} {d}$?", K(lo, hi), K(*edge), wrong=[(W(lo, hi), f"These values are {'more' if less else 'less'} than {d} from {c0}."), (K(-hi, -lo), "Has the wrong sign on the center."), (K(-d, d), f"Leaves out the {abs(c0)}."), (f"$x {'<' if less else '>'} {hi}$", "Solves only the case where the inside is positive.")],
             step=f"$|x {signed(-c0)}|$ is the distance from $x$ to {m(c0)}.", trap="Less than a distance gives one interval. Greater than a distance gives two pieces.", full=f"The distance is {'less' if less else 'greater'} than {d}. {d} below {m(c0)} is {m(lo)}, and {d} above is {m(hi)}. So the answer is {K(lo, hi)}.", how="Used distance, then tested the whole numbers from −60 to 60.")


@act("math.algebra.inequalities", 3, "make a fraction as large as possible")
def largest_possible_quotient(r):
    a, b, c_, d = r.randrange(2, 9), r.randrange(10, 25), r.randrange(2, 6), r.randrange(6, 13)
    ask = r.random() < .6
    key = F(b, c_) if ask else F(a, d)
    allv = [F(x, y) for x in range(a, b + 1) for y in range(c_, d + 1)]
    return Q(f"Given that ${a} \\le x \\le {b}$ and ${c_} \\le y \\le {d}$, what is the {'greatest' if ask else 'least'} possible value of ${fr('x', 'y')}$?", key, max(allv) if ask else min(allv), show=m, shuffle=True, wrong=[(F(b, d), "Uses the greatest value of both. A greater bottom makes the fraction smaller."), (F(a, c_), "Uses the least value of both. A smaller bottom makes the fraction greater."), (F(a, d) if ask else F(b, c_), f"This is the {'least' if ask else 'greatest'} possible value."), (F(b - a, d - c_), "Divides the lengths of the two intervals.")],
             step=f"A fraction is {'greatest' if ask else 'least'} when its top is as {'large' if ask else 'small'} as possible and its bottom is as {'small' if ask else 'large'} as possible.", trap="The top and the bottom pull in opposite directions.", full=f"Use $x = {b if ask else a}$ and $y = {c_ if ask else d}$: {m(key)}.", how="Chose the ends, then checked every pair of whole numbers.")


@act("math.algebra.systems", 3, "where a line and a parabola meet")
def meeting_points(r):
    p, q = sorted(r.sample(range(-5, 7), 2))
    k, b = r.choice([-3, -2, -1, 1, 2, 3, 4]), r.randrange(-6, 8)
    if p == 0 or q == 0 or p == -q or b == 0:
        return None
    # x^2 + ux + w = kx + b with roots p, q
    u, w = k - (p + q), b + p * q
    if u == 0 or w == 0:
        return None
    P = lambda x, y: f"$({x}, {y})$"  # noqa: E731
    f, g = (lambda x: x * x + u * x + w), (lambda x: k * x + b)
    x0 = r.choice([p, q])
    opts = [(x0, g(x0)), (-x0, g(-x0)), (x0, f(0)), (0, w), (0, b), (-p if x0 == q else -q, f(-p if x0 == q else -q)), (g(x0), x0)]
    why = [None, "This point is on the line only. It has the wrong sign on $x$.", "Has the right $x$-value, but not the right $y$-value.", "This is where the parabola crosses the $y$-axis.", "This is where the line crosses the $y$-axis.", "This point is on the parabola only.", "Swaps the coordinates."]
    good = [o for o in dict.fromkeys(opts) if f(o[0]) == o[1] == g(o[0])]
    if len(good) != 1:
        return None
    return Q(f"The graphs of $y = {poly([1, u, w])}$ and $y = {lin(k, b)}$ intersect at one of the following $(x, y)$ points. Which one?", P(*opts[0]), P(*good[0]), wrong=[(P(*o), t) for o, t in zip(opts[1:], why[1:])],
             step=f"Set the two expressions equal: ${poly([1, u - k, w - b])} = 0$.", trap="The point has to satisfy both equations. Several choices satisfy only one.", full=f"The solutions are $x = {p}$ and $x = {q}$. For $x = {x0}$, the line gives $y = {k}({x0}) {signed(b)} = {g(x0)}$.".replace(f"= {k}(", f"= {'-' if k == -1 else '' if k == 1 else k}("), how="Solved for x, then tested every choice in both equations.")


@act("math.algebra.quadratics", 2, "from solutions back to an equation")
def equation_from_roots(r):
    p, q = r.sample([t for t in range(-9, 10) if t], 2)
    if abs(p) == abs(q):
        return None
    E = lambda b, c0: f"${poly([1, b, c0])} = 0$"  # noqa: E731
    vals = [(1, b, c0) for b in range(-20, 21) for c0 in (p * q,) if all(t * t + b * t + c0 == 0 for t in (p, q))]
    return Q(f"Which of the following equations has solutions $x = {p}$ and $x = {q}$?", E(-(p + q), p * q), E(*only(vals)[1:]), wrong=[(E(p + q, p * q), "Has the wrong sign on the middle term. Its solutions are the opposites of these."), (E(-(p + q), -p * q), "Has the wrong sign on the constant."), (E(p * q, -(p + q)), "Swaps the sum and the product."), (E(p + q, -p * q), "Has the wrong sign on both the middle term and the constant.")],
             step=f"A solution $x = {p}$ comes from the factor ${lin(1, -p)}$.", trap="The sign in the factor is the opposite of the sign of the solution.", full=f"$({lin(1, -p)})({lin(1, -q)}) = {poly([1, -(p + q), p * q])}$.", how="Multiplied the factors, then put both solutions into the equation.")


@act("math.algebra.quadratics", 3, "find all zeros from one factor")
def remaining_zeros(r):
    a, b, c_ = r.sample([t for t in range(-6, 7) if t], 3)
    co = [1, -(a + b + c_), a * b + a * c_ + b * c_, -a * b * c_]
    if 0 in co or len({abs(a), abs(b), abs(c_)}) < 3:
        return None
    p = lambda x: x**3 + co[1] * x * x + co[2] * x + co[3]  # noqa: E731
    L = lambda *v: "$" + "$, $".join(map(str, sorted(v)[:-1])) + f"$, and ${sorted(v)[-1]}$"  # noqa: E731
    z = [x for x in range(-300, 301) if p(x) == 0]
    return Q(f"The polynomial function $p(x) = {poly(co)}$ has $({lin(1, -a)})$ as one of its factors. What are all the zeros of $p$?", L(a, b, c_), L(*z), wrong=[(L(-a, -b, -c_), "Takes the numbers from the factors without changing their signs."), (L(a, -b, -c_), "Has the wrong signs on the two zeros from the quadratic factor."), (L(-a, b, c_), f"Has the wrong sign on the zero from $({lin(1, -a)})$."), (L(a, b, -c_), "Has the wrong sign on one of the zeros.")],
             step=f"Divide by ${lin(1, -a)}$ to get ${poly([1, -(b + c_), b * c_])}$.", trap="A factor $x - 3$ gives the zero 3, not −3.", full=f"${poly([1, -(b + c_), b * c_])} = ({lin(1, -b)})({lin(1, -c_)})$. With $({lin(1, -a)})$, the zeros are {L(a, b, c_)}.", how="Divided and factored, then tested whole numbers in the polynomial.")


@act("math.algebra.quadratics", 3, "remainder of a polynomial division")
def remainder_when_divided(r):
    a = r.choice([-3, -2, -1, 2, 3, 4])
    b, c_, d = (r.choice([-1, 1]) * r.randrange(1, 9) for _ in range(3))
    f = lambda x: x**3 + b * x * x + c_ * x + d  # noqa: E731
    q1 = b + a
    q2 = c_ + a * q1
    rem = d + a * q2
    if rem == 0 or f(-a) == rem:
        return None
    return Q(f"What is the remainder when ${poly([1, b, c_, d])}$ is divided by ${lin(1, -a)}$?", m(rem), m(f(a)), wrong=_txt([(f(-a), f"Substitutes ${-a}$. The divisor ${lin(1, -a)}$ is 0 when $x = {a}$."), (d, "This is the constant term, which is the remainder on division by $x$."), (-rem, "Has the wrong sign."), (q2, "This is the last coefficient of the quotient, not the remainder."), (0, f"The remainder is 0 only when ${lin(1, -a)}$ is a factor.")]),
             step=f"The remainder on division by $x - a$ is the value of the polynomial at $a$. Here $a = {a}$.", trap=f"Use the number that makes ${lin(1, -a)}$ equal to 0.", full=f"${pw(par(a), 3)} {signed(b)}({a})^2 {signed(c_)}({a}) {signed(d)} = {num(rem)}$.", how="Did the long division, then used the remainder theorem.")


# ---- functions ----
@act("math.functions.notation", 2, "choose the right piece of a piecewise function")
def right_piece(r):
    a, b, c_, d = r.randrange(1, 6), r.randrange(1, 9), r.randrange(1, 7), r.randrange(-3, 4)
    x = d - r.randrange(1, 5) if r.random() < .6 else d
    lo, hi = (lambda t: t * t - a), (lambda t: b - c_ * t)
    val = lo(x) if x < d else hi(x)
    pieces = [(lambda t: t < d, lo), (lambda t: t >= d, hi)]
    if lo(x) == hi(x):
        return None
    return Q(f"The function $f$ is defined by $f(x) = \\begin{{cases}} x^2 - {a} & \\text{{for }} x < {d} \\\\ {b} - {c_ if c_ > 1 else ''}x & \\text{{for }} x \\ge {d} \\end{{cases}}$. What is $f({x})$?", m(val), m(only(g(x) for test, g in pieces if test(x))), wrong=_txt([(hi(x) if x < d else lo(x), "Uses the rule for the other part of the domain."), (lo(x) + hi(x), "Adds the values from both rules. Only one rule applies."), ((-x * x - a) if x < d else b + c_ * x, "Has a sign error with the negative number." if x < 0 else "Has a sign error."), (x * x + a if x < d else c_ * x - b, "Has the wrong sign inside the rule."), (x, "This is the input, not the output.")]),
             step=f"${x} " + ('<' if x < d else '\\ge') + f" {d}$, so use the {'first' if x < d else 'second'} rule.", trap="Check the condition before you substitute." if x != d else "The boundary belongs to the piece with $\\ge$.", full=f"$f({x}) = " + (f"({x})^2 - {a}" if x < d else f"{b} - {c_ if c_ > 1 else ''}({x})") + f" = {val}$.", how="Picked the rule, then tested both conditions.")


@act("math.functions.notation", 2, "read a composition from a table")
def table_inside_a_table(r):
    f, g = r.sample(range(1, 6), 5), r.sample(range(1, 6), 5)
    a = r.randrange(1, 6)
    F_, G = dict(zip(range(1, 6), f)), dict(zip(range(1, 6), g))
    key = F_[G[a]]
    pairs = {x: y for x, y in F_.items()}
    if len({key, G[F_[a]], F_[a], G[a]}) < 3:
        return None
    return Q(f"The table gives values of $f(x)$ and $g(x)$ for some values of $x$. What is the value of $f(g({a}))$?", key, pairs[dict(zip(range(1, 6), g))[a]], wrong=[(G[F_[a]], f"This is $g(f({a}))$. The inside function goes first."), (F_[a], f"This is $f({a})$."), (G[a], f"This is $g({a})$, which still has to go into $f$."), (F_[a] * G[a], "Multiplies the two values. The parentheses mean a function of a function."), (F_[a] + G[a], "Adds the two values.")],
             figure={"kind": "table", "columns": ["x", "f(x)", "g(x)"], "rows": [[x, F_[x], G[x]] for x in range(1, 6)]},
             step=f"Start inside: $g({a}) = {G[a]}$.", trap="Work from the inside out.", full=f"$g({a}) = {G[a]}$, and $f({G[a]}) = {key}$.", how="Read the table twice, in order.")


@act("math.functions.notation", 3, "find an inverse function")
def undo_the_function(r):
    a, b, kind = r.randrange(2, 9), r.choice([-1, 1]) * r.randrange(1, 10), r.choice(["lin", "root", "cube"])
    inv = "f^{-1}(x)"
    if kind == "lin":
        st, key, f, g = f"f(x) = {lin(a, b)}", fr(lin(1, -b), a), (lambda x: a * x + b), (lambda x: F(x - b) / a)
        W = [(fr(lin(1, b), a), "Has the wrong sign on the constant."), (fr("x", a) + f" {signed(-b)}", f"Divides $x$ by {a} but not the {abs(b)}."), (fr(1, lin(a, b)), "This is the reciprocal, not the inverse."), (lin(-a, -b), "This is the opposite of the function, not the inverse.")]
    elif kind == "root":
        st, key, f, g = f"f(x) = \\sqrt{{{lin(a, b)}}}", fr(poly([1, 0, -b]), a), None, None
        W = [(fr(poly([1, 0, b]), a), "Has the wrong sign on the constant."), (fr("x^2", a) + f" {signed(-b)}", f"Divides $x^2$ by {a} but not the {abs(b)}."), (f"({lin(a, b)})^2", "Squares the inside. That does not undo the function."), (fr(1, f"\\sqrt{{{lin(a, b)}}}"), "This is the reciprocal, not the inverse.")]
    else:
        st, key, f, g = f"f(x) = x^3 {signed(b)}", f"\\sqrt[3]{{{lin(1, -b)}}}", None, None
        W = [(f"\\sqrt[3]{{{lin(1, b)}}}", "Has the wrong sign on the constant."), (f"\\sqrt[3]{{x}} {signed(-b)}", f"Takes the cube root before moving the {abs(b)}."), (fr(1, f"x^3 {signed(b)}"), "This is the reciprocal, not the inverse."), (f"(x {signed(-b)})^3", "Cubes instead of taking the cube root.")]
    fwd = {"lin": lambda x: a * x + b, "root": lambda x: (a * x + b) ** .5, "cube": lambda x: x**3 + b}[kind]
    back = {"lin": lambda y: (y - b) / a, "root": lambda y: (y * y - b) / a, "cube": lambda y: (y - b) ** (1 / 3)}[kind]
    ok = all(abs(back(fwd(t)) - t) < 1e-9 for t in (5, 7, 11))
    dom = f" for $x \\ge {num(F(-b, a))}$" if kind == "root" else ""
    return Q(f"Given that ${st}${dom}, which of the following expressions is equal to ${inv}$, the inverse function" + ('' if kind != 'root' else ', for $x \\ge 0$') + "?", f"${key}$", f"${key}$" if ok else None, wrong=[(f"${t}$", w) for t, w in W],
             step="Write $y = f(x)$, swap $x$ and $y$, and solve for $y$.", trap="$f^{-1}(x)$ means the inverse function. It does not mean 1 over $f(x)$.", full="Undo the steps in the opposite order: " + {"lin": f"{'subtract' if b > 0 else 'add'} {abs(b)}, then divide by {a}.", "root": f"square, then {'subtract' if b > 0 else 'add'} {abs(b)}, then divide by {a}.", "cube": f"{'subtract' if b > 0 else 'add'} {abs(b)}, then take the cube root."}[kind], how="Undid the steps, then checked that the two functions cancel at three values.")


@act("math.functions.graphs", 2, "shift a graph up, down, left or right")
def which_shift(r):
    k, d, side = r.choice([2, 3, 4, 5, -2, -3, -4]), r.randrange(1, 9), r.choice(["left", "right", "up", "down"])
    base = f"f(x) = {k}x^2"
    new = {"left": f"f(x + {d})", "right": f"f(x - {d})", "up": f"f(x) + {d}", "down": f"f(x) - {d}"}[side]
    vx, vy = only((x, y) for x in range(-9, 10) for y in range(-9, 10) if y == {"left": 0, "right": 0, "up": d, "down": -d}[side] and x == {"left": -d, "right": d, "up": 0, "down": 0}[side])
    real = "left" if vx < 0 else "right" if vx > 0 else "up" if vy > 0 else "down"
    S = lambda w: f"It moves {w} {d} coordinate unit{'s' if d > 1 else ''}."  # noqa: E731
    opp = {"left": "right", "right": "left", "up": "down", "down": "up"}
    return Q(f"Let ${base}$. In the standard $(x, y)$ coordinate plane, the graph of $y = f(x)$ is changed to the graph of $y = {new}$. How does the graph move?", S(side), S(real), wrong=[(S(w), (f"A change inside the parentheses moves the graph the opposite way from its sign." if side in ("left", "right") else f"{'Adding to' if side == 'up' else 'Subtracting from'} $f(x)$ moves the graph {side}.") if w == opp[side] else ("The change is " + ("inside" if side in ("left", "right") else "outside") + " the parentheses, so the graph moves " + ("left or right." if side in ("left", "right") else "up or down."))) for w in opp if w != side],
             step=f"The {d} is {'inside' if side in ('left', 'right') else 'outside'} the parentheses, so the graph moves {'left or right' if side in ('left', 'right') else 'up or down'}.", trap="Inside the parentheses, the direction is the opposite of the sign.", full=f"The vertex moves from $(0, 0)$ to $({vx}, {vy})$, which is {d} {side}.", how="Used the rule, then followed the vertex.")


@act("math.functions.graphs", 2, "domain and range from a graph")
def range_of_a_piece(r):
    h, k, a = r.choice([-1, 0, 1, 2]), r.choice([-3, -2, -1, 1, 2]), r.choice([1, -1])
    L, R_ = r.choice([1, 2]), r.choice([1, 2])
    if L == R_:
        R_ = 3 - L
    x1, x2 = h - L, h + R_
    f = lambda x: a * (x - h) ** 2 + k  # noqa: E731
    ys = [f(F(x1) + F(t, 4)) for t in range(4 * (x2 - x1) + 1)]
    lo, hi = min(ys), max(ys)
    ask = r.random() < .5
    I = lambda p, q, v: f"${num(p)} \\le {v} \\le {num(q)}$"  # noqa: E731,E741
    e1, e2 = sorted((f(x1), f(x2)))
    key = I(lo, hi, "y") if not ask else I(x1, x2, "x")
    chk = I(*sorted((F(k), F(k + a * max(L, R_) ** 2))), "y") if not ask else I(h - L, h + R_, "x")
    v = "x" if ask else "y"
    return Q(f"The entire graph of the function $y = f(x)$ is shown in the standard $(x, y)$ coordinate plane. What is the {'domain' if ask else 'range'} of $f$?", key, chk, wrong=[(I(x1, x2, v) if not ask else I(lo, hi, v), f"This is the {'domain' if not ask else 'range'}."), (I(e1, e2, v), "Uses the heights of the two endpoints" + (", not their $x$-values." if ask else " and misses the turning point.")), (I(*sorted((F(k), F(h))), v) if h != k else None, "Uses the coordinates of the turning point."), (f"${v} " + ('\\ge' if a > 0 else '\\le') + f" {k}$", "Uses only the turning point as a limit. This graph has two endpoints."), (f"All real numbers", "The graph stops at two endpoints.")],
             figure={"kind": "plot", "functions": [{"expr": f"{a}*(x - {h})^2 + {k}".replace("- -", "+ ").replace("+ -", "- "), "domain": [x1, x2]}], "points": [{"x": x1, "y": int(f(x1))}, {"x": x2, "y": int(f(x2))}], "x": {"min": -6, "max": 6, "step": 1}, "y": {"min": -8, "max": 8, "step": 1}},
             step=f"The {'domain is the set of $x$-values, from left to right' if ask else 'range is the set of $y$-values, from lowest to highest'}.", trap="The domain is about $x$. The range is about $y$, and the turning point counts.", full=(f"The graph runs from $x = {x1}$ to $x = {x2}$." if ask else f"The {'lowest' if a > 0 else 'highest'} point is at $y = {k}$, and the {'highest' if a > 0 else 'lowest'} endpoint is at $y = {num(hi if a > 0 else lo)}$."), how="Read the ends and the turning point, then computed heights along the curve.")


@act("math.functions.graphs", 3, "asymptotes of a rational function")
def lines_it_never_meets(r):
    a, b, p, q = r.randrange(2, 9), r.choice([-1, 1]) * r.randrange(1, 9), r.randrange(1, 5), r.choice([-1, 1]) * r.randrange(1, 9)
    v, h = F(-q, p), F(a, p)
    if a * q == b * p or a == p or v == h or b == 0 or F(-b, a) == v:
        return None
    ask = r.random() < .5
    f = lambda x: F(a * x + b) / (p * x + q)  # noqa: E731
    if ask:
        key, chk = f"$x = {num(v)}$", f"$x = {num(only(F(t, p) for t in range(-60, 61) if p * F(t, p) + q == 0))}$"
        W = [(f"$x = {num(-v)}$", "Has the wrong sign. The bottom is not 0 there."), (f"$x = {num(F(-b, a))}$", "This makes the top 0, so it is an $x$-intercept."), (f"$y = {num(h)}$", "This is the horizontal asymptote."), (f"$x = {num(F(b, q))}$", "Uses the two constants. That is the $y$-intercept.")]
    else:
        far = f(F(10**9))
        key, chk = f"$y = {num(h)}$", f"$y = {num(min((h, F(b, q), F(p, a), v), key=lambda t: abs(t - far)))}$"
        W = [(f"$x = {num(v)}$", "This is the vertical asymptote."), (f"$y = {num(F(p, a))}$", "Turns the ratio of the leading coefficients upside down."), (f"$y = {num(F(b, q))}$", "Uses the two constants. That is the $y$-intercept."), ("$y = 0$", "That happens only when the bottom has a greater degree than the top.")]
    return Q(f"In the standard $(x, y)$ coordinate plane, what is the {'vertical' if ask else 'horizontal'} asymptote of the graph of $y = {fr(lin(a, b), lin(p, q))}$?", key, chk, wrong=W,
             step=(f"A vertical asymptote is where the bottom is 0: ${lin(p, q)} = 0$." if ask else "For very large $x$, only the leading terms matter."), trap="Vertical comes from a zero in the bottom. Horizontal comes from the leading coefficients.", full=(f"${lin(p, q)} = 0$ gives $x = {num(v)}$, and the top is not 0 there." if ask else f"${fr(poly([a, 0]), poly([p, 0]))} = {num(h)}$, so the graph levels off at $y = {num(h)}$."), how="Used the rule, then evaluated the function " + ("near the zero of the bottom." if ask else "at a very large number."))


@act("math.functions.graphs", 3, "match a cubic graph to its factors")
def factors_from_a_graph(r):
    a, b, c_ = sorted(r.sample([-4, -3, -2, -1, 1, 2, 3, 4], 3))
    if a + b + c_ == 0 or {a, b, c_} == {-a, -b, -c_}:
        return None
    s = r.choice([1, -1])
    k = F(s, 2) if max(abs(a * b * c_), 1) > 7 else F(s)
    f = lambda x: k * (x - a) * (x - b) * (x - c_)  # noqa: E731
    top = max(abs(float(f(F(t, 8)))) for t in range(8 * a, 8 * c_ + 1))
    if top > 14:
        return None
    E = lambda sg, *z: f"$y = {'-' if sg < 0 else ''}{fr(1, 2) if abs(k) != 1 else ''}" + "".join(f"({lin(1, -t)})" for t in sorted(z)) + "$"  # noqa: E731
    return Q("The graph of a polynomial function is shown in the standard $(x, y)$ coordinate plane. Which of the following could be its equation?", E(s, a, b, c_), E(1 if f(c_ + 1) > 0 else -1, *[t for t in range(-6, 7) if f(t) == 0]), wrong=[(E(s, -a, -b, -c_), "Its $x$-intercepts are the opposites of the ones shown."), (E(-s, a, b, c_), "It has the right $x$-intercepts, but its ends point the other way."), (E(-s, -a, -b, -c_), "Its $x$-intercepts and its ends are both wrong."), (E(s, a, b, -c_) if -c_ not in (a, b) else None, f"It would cross the $x$-axis at ${-c_}$, not at ${c_}$.")],
             figure={"kind": "plot", "functions": [{"expr": f"{float(k)}*(x - {a})*(x - {b})*(x - {c_})".replace("- -", "+ ")}], "points": [{"x": t, "y": 0} for t in (a, b, c_)], "x": {"min": -6, "max": 6, "step": 1}, "y": {"min": -16, "max": 16, "step": 4}},
             step=f"The graph crosses the $x$-axis at ${a}$, ${b}$, and ${c_}$.", trap="An intercept at 3 gives the factor $x - 3$. Then check which way the ends point.", full=f"The factors are $({lin(1, -a)})$, $({lin(1, -b)})$, and $({lin(1, -c_)})$. The right end goes {'up' if s > 0 else 'down'}, so the leading coefficient is {'positive' if s > 0 else 'negative'}.", how="Read the intercepts, then tested whole numbers and the right end.")


@act("math.functions.exponential_log", 3, "combine logarithms")
def join_the_logs(r):
    b, e = r.choice([(2, 3), (2, 4), (2, 5), (2, 6), (3, 2), (3, 3), (3, 4), (5, 2), (5, 3), (10, 2), (10, 3), (4, 3), (6, 2)])
    n, minus = b**e, r.random() < .5
    if minus:
        y = r.randrange(2, 10)
        x = n * y
    else:
        ds = [d for d in range(2, n) if n % d == 0]
        if not ds:
            return None
        x = r.choice(ds)
        y = n // x
        if x == y or 1 in (x, y):
            return None
    pow_ = lambda t: next((k for k in range(1, 12) if b**k == t), None)  # noqa: E731
    if pow_(x) and pow_(y):
        return None
    k = 0
    v = F(x, y) if minus else F(x * y)
    while v > 1:
        v, k = v / b, k + 1
    lg = "\\log" if b == 10 else f"\\log_{{{b}}}"
    return Q(f"What is the value of ${lg} {num(x)} {'-' if minus else '+'} {lg} {num(y)}$?", e, k, wrong=[(n, f"This is the {'quotient' if minus else 'product'}. The logarithm of it still has to be taken."), (x - y if minus else x + y, f"{'Subtracts' if minus else 'Adds'} the numbers and leaves out the logarithm."), (e + 1, f"${b}^{e + 1}$ is {b**(e + 1):,}, which is too great."), (e - 1 if e > 2 else None, f"${b}^{e - 1}$ is {b**(e - 1):,}, which is too small."), (F(n, b) if n // b != e else None, f"Divides by {b} instead of finding the exponent."), (b if b != e else None, "This is the base."), (n * b if n < 200 else None, "Multiplies by the base instead of finding the exponent.")],
             step=f"Combine them: ${lg} {num(x)} {'-' if minus else '+'} {lg} {num(y)} = {lg} {num(n)}$.", trap=f"{'Subtracting' if minus else 'Adding'} logarithms means {'dividing' if minus else 'multiplying'} the numbers inside.", full=f"{x:,} {'÷' if minus else '×'} {y:,} = {n:,}, and ${b}^{e} = {num(n)}$, so the value is {e}.", how="Used the rule, then divided by the base again and again.")


@act("math.functions.exponential_log", 3, "solve an equation with e")
def natural_log_solution(r):
    a, k, n = r.randrange(2, 9), r.choice([1, 1, 2, 3]), r.randrange(2, 13)
    L = lambda inside, div=1: f"$\\ln {inside}$" if div == 1 else f"$\\frac{{\\ln {inside}}}{{{div}}}$"  # noqa: E731
    x = log(n) / k
    if abs(a * exp(k * x) - a * n) > 1e-9:
        return None
    alt = next(t for t, v in ((L(n, k), log(n) / k), (L(a * n, k), log(a * n) / k)) if abs(a * exp(k * v) - a * n) < 1e-9)
    ek = "e^x" if k == 1 else f"e^{{{k}x}}"
    return Q(f"What is the real solution of the equation ${a}{ek} = {a * n}$?", L(n, k), alt, wrong=[(L(a * n, k), f"Takes the logarithm before dividing by {a}."), (f"${fr(n, k) if k > 1 else n}$", "Leaves out the logarithm."), ("$" + fr(f'\\ln {a * n}', a if k == 1 else a * k) + "$", f"Takes the logarithm first and then divides by {a}. The {a} multiplies the power, so it has to go before the logarithm."), (f"$e^{{{n}}}$", "Raises $e$ to a power instead of taking a logarithm."), (f"${k}\\ln {n}$" if k > 1 else None, f"Multiplies by {k} instead of dividing.")],
             step=f"Divide by {a} first: ${ek} = {n}$.", trap=f"The {a} is not part of the power, so it has to go before you take a logarithm.", full=f"Taking the natural logarithm gives ${'' if k == 1 else k}x = \\ln {n}$, so $x$ is {L(n, k)}.", how="Solved with logarithms, then put the decimal value back.")


# ---- sequences ----
@act("math.functions.sequences", 1, "a later term of an arithmetic sequence")
def arithmetic_term(r):
    a, d, n = r.randrange(-9, 20), r.choice([-7, -6, -4, -3, 3, 4, 5, 6, 7, 8, 9, 11]), r.randrange(12, 41)
    t = a
    for _ in range(n - 1):
        t += d
    key = a + (n - 1) * d
    first = ", ".join(m(a + i * d) for i in range(4))
    return Q(f"The first 4 terms of an arithmetic sequence are {first}. What is the {ordinal(n)} term of the sequence?", key, t, show=m, wrong=[(a + n * d, f"Adds the difference {n} times. From the 1st term to the {ordinal(n)} there are {n - 1} steps."), (n * d, "Leaves out the first term."), (a + (n - 2) * d, f"Adds the difference only {n - 2} times."), (a * n, f"Multiplies the first term by {n}."), (a + 3 * d + n * d, "Starts counting from the 4th term.")], ok=lambda v: True,
             step=f"The common difference is {m(d)}, and there are {n - 1} steps from the 1st term to the {ordinal(n)}.", trap=f"The {ordinal(n)} term is {n - 1} steps from the first, not {n}.", full=f"${a} + {n - 1}({d}) = {key}$.", how="Used the formula, then added the difference one step at a time.")


@act("math.functions.sequences", 2, "follow a rule that uses earlier terms")
def rule_from_the_last_term(r):
    a, k, c_, n = r.randrange(1, 7), r.choice([2, 3, -2]), r.choice([-1, 1]) * r.randrange(1, 8), r.choice([4, 5])
    t = [a]
    for _ in range(n + 1):
        t.append(k * t[-1] + c_)
    if len({abs(v) for v in t}) < n + 2 or abs(t[n - 1]) < 5:
        return None
    # closed form: fixed point
    p = F(c_, 1 - k)
    chk = (a - p) * F(k) ** (n - 1) + p
    return Q(f"A sequence is defined by $a_1 = {a}$ and $a_n = {k}a_{{n-1}} {signed(c_)}$ for $n \\ge 2$. What is the value of $a_{n}$?", m(t[n - 1]), m(chk), wrong=_txt([(t[n - 2], f"This is $a_{n - 1}$, one term too early."), (t[n], f"This is $a_{n + 1}$, one term too far."), (k * n + c_, f"Uses {n} in place of the term before."), (a * k ** (n - 1), f"Leaves out the {abs(c_)} at each step."), (a * k ** (n - 1) + c_, f"Uses the {abs(c_)} only once, at the end.")]),
             step=f"Work one term at a time: $a_2 = {k}({a}) {signed(c_)} = {t[1]}$.", trap="Each step uses the term just before it, not the number of the term.", full=f"The terms are {', '.join(m(v) for v in t[:n])}, so $a_{n}$ is {m(t[n - 1])}.", how="Computed term by term, then used a direct formula.")


@act("math.functions.sequences", 3, "add the terms of an arithmetic sequence")
def total_of_the_rows(r):
    a, d, n = r.randrange(8, 31), r.randrange(2, 6), r.randrange(8, 25)
    s = F(n * (2 * a + (n - 1) * d), 2)
    who, one, more = r.choice([("The first row of a theater has {a} seats. Each row after the first has {d} more seats than the row in front of it. The theater has {n} rows.", "seats", "How many seats are in the theater?"), ("On the first day of training, a runner does {a} sit-ups. Each day after that, she does {d} more sit-ups than on the day before.", "sit-ups", "How many sit-ups does she do in all during the first {n} days?")])
    last = a + (n - 1) * d
    return Q((who + " " + more).format(a=a, d=d, n=n), s, sum(a + i * d for i in range(n)), wrong=[(last, f"This is the last {'row' if one == 'seats' else 'day'} only."), (n * a, f"Leaves out the {d} extra each time."), (n * last, f"Uses the greatest number every time."), (F(n * (2 * a + n * d), 2) if n * n * d % 2 == 0 else None, f"Counts {n} increases. There are only {n - 1}."), (n * a + (n - 1) * d, "Adds the total increase only once.")], ok=WHOLE,
             step=f"The last {'row has' if one == 'seats' else 'day has'} ${a} + {n - 1}({d}) = {last}$.", trap="The question asks for the total, not the last term.", full=f"The average of the first and the last is ({a} + {last}) ÷ 2 = {dec(F(a + last, 2))}. Times {n}, that is {dec(s)}.", how="Used the average of the ends, then added every term.")


# ---- trigonometric functions ----
@act("math.functions.trig_functions", 3, "sine and cosine on the unit circle")
def unit_circle_value(r):
    d = r.choice([120, 135, 150, 210, 225, 240, 300, 315, 330])
    fn = r.choice(["sin", "cos"])
    ref = min(d % 180, 180 - d % 180)
    V = {.5: "\\frac{1}{2}", 2**.5 / 2: "\\frac{\\sqrt{2}}{2}", 3**.5 / 2: "\\frac{\\sqrt{3}}{2}"}
    mag = {("sin", 30): "\\frac{1}{2}", ("sin", 45): "\\frac{\\sqrt{2}}{2}", ("sin", 60): "\\frac{\\sqrt{3}}{2}", ("cos", 30): "\\frac{\\sqrt{3}}{2}", ("cos", 45): "\\frac{\\sqrt{2}}{2}", ("cos", 60): "\\frac{1}{2}"}[(fn, ref)]
    q = d // 90 + 1
    pos = q in ((1, 2) if fn == "sin" else (1, 4))
    key = f"${'' if pos else '-'}{mag}$"
    v = (sin if fn == "sin" else cos)(radians(d))
    chk = "$" + ("-" if v < 0 else "") + next(t for x, t in V.items() if abs(abs(v) - x) < 1e-9) + "$"
    rad = F(d, 180)
    ang = f"\\frac{{{rad.numerator}\\pi}}{{{rad.denominator}}}"
    others = [t for t in V.values() if t != mag]
    return Q(f"What is the value of $\\{fn}\\left({ang}\\right)$?", key, chk, wrong=[(f"${'-' if pos else ''}{mag}$", f"Has the wrong sign for quadrant {['I', 'II', 'III', 'IV'][q - 1]}."), *[(f"${'' if pos else '-'}{t}$", "Uses the value for a different reference angle." if ref == 45 else f"Has the right sign, but not the value for a reference angle of {ref}°.") for t in others], (f"${'-' if pos else ''}{others[0]}$", "Has the wrong sign and the wrong reference angle.")],
             step=f"${ang}$ is {d}°, in quadrant {['I', 'II', 'III', 'IV'][q - 1]}, with a reference angle of {ref}°.", trap="Cosine goes with $x$ and sine goes with $y$. The quadrant gives the sign.", full=f"$\\{fn} {ref}° = {mag}$, and {'sine' if fn == 'sin' else 'cosine'} is {'positive' if pos else 'negative'} in quadrant {['I', 'II', 'III', 'IV'][q - 1]}.", how="Used the reference angle, then checked with a decimal value.")


@act("math.functions.trig_functions", 4, "one trig value and the quadrant give the others")
def sign_from_the_quadrant(r):
    a, b, h = r.choice([(3, 4, 5), (4, 3, 5), (5, 12, 13), (12, 5, 13), (8, 15, 17), (15, 8, 17), (7, 24, 25), (24, 7, 25)])
    q = r.choice([2, 3, 4])
    sy, sx = (1 if q == 2 else -1), (1 if q == 4 else -1)
    given, want = r.choice([("sin", "cos"), ("sin", "tan"), ("cos", "sin"), ("cos", "tan")])
    V = {"sin": F(sy * a, h), "cos": F(sx * b, h), "tan": F(sy * a, sx * b)}
    rng = {2: "\\frac{\\pi}{2} < \\theta < \\pi", 3: "\\pi < \\theta < \\frac{3\\pi}{2}", 4: "\\frac{3\\pi}{2} < \\theta < 2\\pi"}[q]
    sq = 1 - V[given] ** 2
    oth = only(F(n, h) for n in range(1, h) if F(n, h) ** 2 == sq) * (sx if given == "sin" else sy)
    chk = oth if want != "tan" else (V["sin"] / oth if given == "sin" else oth / V["cos"])
    return Q(f"If $\\{given} \\theta = {num(V[given])}$ and ${rng}$, what is the value of $\\{want} \\theta$?", m(V[want]), m(chk), wrong=_txt([(-V[want], f"Has the wrong sign for quadrant {['I', 'II', 'III', 'IV'][q - 1]}."), (1 / V[want], "Turns the ratio upside down."), (-1 / V[want], "Turns the ratio upside down and has the wrong sign."), (V["tan"] if want != "tan" else oth, f"This is $\\{'tan' if want != 'tan' else ('cos' if given == 'sin' else 'sin')} \\theta$."), (1 - abs(V[given]), f"Subtracts from 1 without squaring. The rule is $\\sin^2 \\theta + \\cos^2 \\theta = 1$.")]),
             step=f"$\\theta$ is in quadrant {['I', 'II', 'III', 'IV'][q - 1]}, where $x$ is {'positive' if sx > 0 else 'negative'} and $y$ is {'positive' if sy > 0 else 'negative'}.", trap="The right triangle gives the size of the ratio. The quadrant gives the sign.", full=f"A right triangle with hypotenuse {h} has legs {min(a, b)} and {max(a, b)}. Here $y = {sy * a}$ and $x = {sx * b}$, so $\\{want} \\theta = {num(V[want])}$.", how="Used the triangle and the quadrant, then the Pythagorean identity.")


@act("math.functions.trig_functions", 3, "read amplitude and midline from a graph")
def wave_on_a_graph(r):
    A, k, B = r.choice([1, 2, 3, 4]), r.choice([-3, -2, -1, 1, 2, 3]), r.choice([1, 2])
    ask = r.choice(["amplitude", "period"])
    top, bot = k + A, k - A
    if A == abs(k) or top == A or abs(top) < 2 or abs(bot) < 2:
        return None
    if ask == "amplitude":
        key, chk, show = F(A), F(top - bot, 2), m
        W = [(F(top - bot), "This is the full distance from the lowest point to the highest. Amplitude is half of it."), (F(top), "This is the greatest value of the function."), (F(abs(bot)), "This is the distance from the lowest point to the $x$-axis."), (F(abs(k)), "This is the distance from the midline to the $x$-axis.")]
    else:
        key, chk = F(2, B), F(4, 2 * B)
        show = lambda v: f"${'' if v == 1 else num(v) if F(v).denominator == 1 else ''}\\pi$" if F(v).denominator == 1 else f"$\\frac{{{'' if F(v).numerator == 1 else F(v).numerator}\\pi}}{{{F(v).denominator}}}$"  # noqa: E731
        W = [(key / 2, "This is half of a cycle, from one midline crossing to the next."), (key * 2, "This covers two full cycles."), (key / 4, "This is one quarter of a cycle, from the midline to a peak."), (key * F(3, 4), "This is three quarters of a cycle.")]
    P = lambda t: round(t * 3.14159265, 4)  # noqa: E731
    return Q(f"The graph of $y = f(x)$ is shown in the standard $(x, y)$ coordinate plane, where $f$ is a sine function. One highest point and the next lowest point are marked. What is the {ask} of $f$?", key, chk, show=show, shuffle=True, wrong=W,
             figure={"kind": "plot", "functions": [{"expr": f"{A}*sin({B}*x) + {k}".replace("+ -", "- ")}], "points": [{"x": P(.5 / B), "y": top, "label": f"({'π/2' if B == 1 else 'π/4'}, {top})"}, {"x": P(1.5 / B), "y": bot, "label": f"({'3π/2' if B == 1 else '3π/4'}, {bot})"}], "x": {"min": -1, "max": 7, "step": 1}, "y": {"min": min(bot, 0) - 2, "max": max(top, 0) + 2, "step": 1}},
             step=("Amplitude is half the distance from the lowest point to the highest." if ask == "amplitude" else "From a highest point to the next lowest point is half of a period."), trap=("The graph is not centered on the $x$-axis, so the highest value is not the amplitude." if ask == "amplitude" else "A full period runs from one highest point to the next highest point."), full=(f"({top} − {par(bot)}) ÷ 2 = {A}." if ask == "amplitude" else f"The marked points are {show(key / 2)} apart, so the period is {show(key)}."), how="Read the two marked points, then checked the formula behind the graph.")
