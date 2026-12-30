"""Says what is wrong with a figure, in words, so the model can fix it before the page draws it.

The same rules as chatkit's figures/check.ts and solve.ts. A figure that passes here is drawn exactly.
"""
from __future__ import annotations

import math
import re
from typing import Any

KINDS = ("mermaid", "geometry", "plot", "chart", "table", "numberline", "venn", "argument", "steps", "question", "svg", "html")
FUNCS = {"sin", "cos", "tan", "sqrt", "abs", "ln", "log", "exp", "floor", "ceil", "asin", "acos", "atan", "cbrt", "sign"}

# Sent back with a problem, so the prompt need not hold every shape.
SHAPES = {
    "geometry": 'points:{A:[0,0],B:[4,0],C:{dist:{A:3,B:5},side:"left"}}. Other points: {from:"A",dist:3,angle:40,toward:"B"}, {angles:{A:40,B:60}}, {on:["A","B"],at:0.5}, '
                '{foot:"C",on:["A","B"]}, {meet:[["A","B"],["C","D"]]}, {circle:"k",at:30}. segments:[{ends:["A","B"],label:"4",ticks,dash}], angles:[{at:"A",from:"B",to:"C",label:"90°",right:true}], '
                'circles:[{id:"k",center:"O",radius:2,label}], polygons:[{points:["A","B","C"],fill:true}], labels:[{at,text}]',
    "plot": 'functions:[{expr:"x^2-2",label,domain:[0,3]}], points:[{x:1,y:2,label,open:true}], regions:[{where:"y > 2x - 1"}], x:[-5,5], y:[-5,5]',
    "chart": 'type:"bar"|"line"|"scatter"|"box", categories:["Mon"], series:[{name,data:[3]}], unit. scatter data: [[x,y]]. box data: [{min,q1,median,q3,max}]',
    "table": 'columns:["x","y"], rows:[[1,2]]',
    "numberline": "min:-5, max:5, points:[{at:2,label,open:true}], intervals:[{from:-1,to:3,open_from:true}]. Leave from or to out for a ray",
    "venn": 'sets:[{label:"French"},{label:"Spanish"}], regions:{"0":12,"1":9,"01":4,"none":5}, shade:["01"]',
    "argument": 'premises:["..."], gap:"...", conclusion:"..."',
    "steps": 'items:[{title,detail}]',
    "question": 'question_id:"...", or question:{stem:"...",choices:[{id:"A",text:"..."}],key:"A",explanation:{key_step,trap}}',
}


class FigureError(ValueError):
    pass


def check(spec: Any) -> str | None:
    """The problem, or None when the figure is good. Labels that disagree with the drawing count, unless to_scale is false."""
    try:
        _check(spec)
        if spec["kind"] == "geometry" and spec.get("to_scale") is not False:
            wrong = _disagreements(spec, solve(spec))
            if wrong:
                return " ".join(wrong) + " Fix the points, or set to_scale to false."
        return None
    except FigureError as e:
        return str(e)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return "The figure is not in a shape the page can read."


def _need(ok: Any, message: str) -> None:
    if not ok:
        raise FigureError(message)


def _text(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _n(v: float) -> str:
    return f"{round(v, 2):g}"


def _check(f: Any) -> None:
    _need(isinstance(f, dict), "It is not an object.")
    kind = f.get("kind")
    _need(_text(kind), "It has no kind.")
    if kind.startswith("x-"):
        return
    _need(kind in KINDS, f'The kind "{kind}" is not known. Use {", ".join(KINDS)}.')
    if kind in ("mermaid", "svg", "html"):
        _need(_text(f.get("source")), "It has no source.")
    elif kind == "geometry":
        _geometry(f)
    elif kind == "plot":
        _need(f.get("functions") or f.get("points") or f.get("regions"), "The plot has nothing to draw.")
        for g in f.get("functions") or []:
            curve(g["expr"])
        for p in f.get("points") or []:
            _need(_num(p.get("x")) and _num(p.get("y")), "A point on the plot needs an x and a y.")
        for r in f.get("regions") or []:
            if "where" in r:
                condition(r["where"])
            else:
                _need(isinstance(r.get("between"), list) and len(r["between"]) == 2, 'A region needs "where", or "between" with two curves.')
                for c in r["between"]:
                    curve(c)
        for n in "xy":
            a = f.get(n)
            if a:
                lo, hi = a if isinstance(a, list) else (a.get("min"), a.get("max"))
                _need(lo is None or hi is None or (_num(lo) and _num(hi) and hi > lo), f"The {n} axis must end after it starts.")
    elif kind == "chart":
        t = f.get("type")
        _need(t in ("bar", "line", "scatter", "box"), f'The chart type "{t}" is not known. Use bar, line, scatter or box.')
        series = f.get("series")
        _need(isinstance(series, list) and series and all(isinstance(s, dict) and isinstance(s.get("data"), list) and s["data"] for s in series), "The chart has no data.")
        for s in series:
            for d in s["data"]:
                if t == "scatter":
                    _need(isinstance(d, list) and len(d) == 2 and all(map(_num, d)), "A scatter chart needs [x, y] pairs.")
                elif t == "box":
                    v = [d.get(k) for k in ("min", "q1", "median", "q3", "max")] if isinstance(d, dict) else []
                    _need(v and all(map(_num, v)) and v == sorted(v), "A box needs min, q1, median, q3 and max in order.")
                else:
                    _need(d is None or _num(d), f"A {t} chart needs plain numbers.")
            if f.get("categories") and t != "scatter":
                _need(len(s["data"]) <= len(f["categories"]), f"There are {len(s['data'])} values for {len(f['categories'])} names.")
    elif kind == "table":
        cols, rows = f.get("columns"), f.get("rows")
        _need(isinstance(cols, list) and cols and isinstance(rows, list), "The table needs columns and rows.")
        _need(all(isinstance(r, list) and len(r) <= len(cols) for r in rows), "A row has more cells than there are columns.")
    elif kind == "numberline":
        lo, hi = f.get("min"), f.get("max")
        _need(_num(lo) and _num(hi) and hi > lo, "A number line needs a max larger than its min.")
        for p in f.get("points") or []:
            _need(_num(p.get("at")) and lo <= p["at"] <= hi, f"The point at {p.get('at')} is off the line.")
        for i in f.get("intervals") or []:
            _need(i.get("from") is None or i.get("to") is None or i["to"] > i["from"], "An interval must end after it starts.")
    elif kind == "venn":
        sets = f.get("sets")
        _need(isinstance(sets, list) and len(sets) in (2, 3), "A Venn diagram needs two or three sets.")
        keys = ["0", "1", "01", "none"] if len(sets) == 2 else ["0", "1", "2", "01", "02", "12", "012", "none"]
        for k in [*(f.get("regions") or {}), *(f.get("shade") or [])]:
            _need(k in keys, f'There is no region "{k}". Use {", ".join(keys)}.')
    elif kind == "argument":
        _need(isinstance(f.get("premises"), list) and f["premises"] and all(map(_text, f["premises"])) and _text(f.get("conclusion")), "An argument needs premises and a conclusion.")
    elif kind == "steps":
        _need(isinstance(f.get("items"), list) and f["items"] and all(_text(i if isinstance(i, str) else i.get("title")) for i in f["items"]), "It has no steps.")
    elif kind == "question":
        q = f.get("question")
        _need(_text(f.get("question_id")) or (isinstance(q, dict) and _text(q.get("stem"))), "The question has no text.")
        if q and not f.get("question_id"):
            ids = [c.get("id") for c in q.get("choices") or []]
            _need(len(ids) >= 2 and len(set(ids)) == len(ids) and all(_text(c.get("text")) for c in q["choices"]), "The question needs two choices or more, each with its own id and text.")
            key = q.get("key")
            keys = key if isinstance(key, list) else [key]
            _need(key and all(k in ids for k in keys), "The question needs a key that is one of its choice ids.")
            if q.get("figure"):
                _check(q["figure"])


# ---- expressions ----
def expression(source: Any) -> None:
    _need(_text(source) and len(source) <= 300, "A function needs an expression in x.")
    s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", source.replace("$", "").replace("\\left|", "|").replace("\\right|", "|"))
    s = s.translate(str.maketrans({"−": "-", "–": "-", "·": "*", "×": "*", "÷": "/", "{": "(", "}": ")", "\\": " ", "²": "2", "³": "3", "√": " ", "π": " "}))
    depth = 0
    for t in re.findall(r"\d+(?:\.\d+)?|\.\d+|[a-zA-Z]+|\S", s):
        if t.isalpha():
            w = t
            while w:
                f = max((k for k in FUNCS | {"pi", "cdot", "times", "x", "y", "e"} if w.startswith(k)), key=len, default="")
                _need(f, f'Cannot read "{t}" in "{source}". Use x.')
                w = w[len(f):]
        elif t in "()":
            depth += 1 if t == "(" else -1
            _need(depth >= 0, f'Cannot read "{source}": a bracket is missing.')
        else:
            _need(re.fullmatch(r"[\d.]+|[-+*/^|,]", t), f'Cannot read "{source}" at "{t}".')
    _need(depth == 0, f'Cannot read "{source}": a bracket is missing.')


def curve(source: Any) -> None:
    expression(re.sub(r"^\s*(?:x|y|[a-zA-Z]\s*\(\s*x\s*\))\s*=\s*", "", str(source)))


def condition(source: Any) -> None:
    for part in re.split(r"\s+and\s+|,|&&?", re.sub(r"≥|\\geq?", ">=", re.sub(r"≤|\\leq?", "<=", str(source)))):
        bits = [b.strip() for b in re.split(r"<=|>=|<|>", part)]
        _need(len(bits) in (2, 3), f'Cannot read the region "{source}". Write it like "y > 2x - 1".')
        _need(any(b in ("x", "y") for b in bits), f'Cannot read the region "{source}". Put x or y alone on one side.')
        for b in bits:
            expression(b)


# ---- geometry ----
XY = tuple[float, float]


def _is_xy(s: Any) -> bool:
    return isinstance(s, list) and len(s) == 2 and all(map(_num, s))


def solve(fig: dict[str, Any]) -> dict[str, XY]:
    """Where every point is, from what must be true of it."""
    pts = fig.get("points")
    _need(isinstance(pts, dict) and pts, "The figure has no points.")
    at: dict[str, XY] = {}
    left = dict(pts)
    while left:
        moved, blocked = False, ""
        for name, spec in list(left.items()):
            needs = [p for p in _parents(name, spec, fig) if p not in at]
            for p in needs:
                _need(p in pts, f"Point {name} depends on {p}, which is not in the figure.")
            if needs:
                blocked = f"Point {name} waits for {' and '.join(needs)}, which waits for it."
                continue
            at[name] = _locate(name, spec, at, fig)
            del left[name]
            moved = True
        _need(moved, blocked)
    return at


def _parents(name: str, s: Any, fig: dict[str, Any]) -> list[str]:
    if _is_xy(s):
        return []
    _need(isinstance(s, dict), f"Point {name} needs two numbers, or a rule such as {{from, dist, angle}}.")
    if "from" in s:
        return [s["from"], *([s["toward"]] if s.get("toward") else [])]
    if "dist" in s:
        return list(s["dist"])
    if "angles" in s:
        return list(s["angles"])
    if "foot" in s:
        return [s["foot"], *s["on"]]
    if "on" in s:
        return list(s["on"])
    if "meet" in s:
        return [p for line in s["meet"] for p in line]
    if "circle" in s:
        c = _circle(name, s["circle"], fig)
        return [c["center"], *([c["through"]] if c.get("through") else [])]
    raise FigureError(f"Point {name} has a rule the page does not know.")


def _circle(name: str, cid: str, fig: dict[str, Any]) -> dict[str, Any]:
    cs = fig.get("circles") or []
    c = next((x for x in cs if x.get("id") == cid), None) or next((x for x in cs if x.get("center") == cid), None)
    _need(c, f"Point {name} is on circle {cid}, which is not in the figure.")
    return c


def _radius(c: dict[str, Any], at: dict[str, XY]) -> float:
    _need(c.get("center") in at, f"A circle is centred on {c.get('center')}, which is not in the figure.")
    if c.get("through"):
        _need(c["through"] in at, f"A circle goes through {c['through']}, which is not in the figure.")
        return math.dist(at[c["center"]], at[c["through"]])
    _need(_num(c.get("radius")) and c["radius"] > 0, f"The circle at {c['center']} needs a radius.")
    return c["radius"]


def _locate(name: str, s: Any, at: dict[str, XY], fig: dict[str, Any]) -> XY:
    if _is_xy(s):
        return (s[0], s[1])

    def offset(a: XY, b: XY, d: float, x: float, h: float) -> XY:
        ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
        return (a[0] + x * ux - h * uy, a[1] + x * uy + h * ux)

    def along(a: XY, b: XY, t: float) -> XY:
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))

    side = -1 if s.get("side") == "right" else 1
    if "from" in s:
        o = at[s["from"]]
        base = math.atan2(at[s["toward"]][1] - o[1], at[s["toward"]][0] - o[0]) if s.get("toward") else 0
        a = base + math.radians(s["angle"])
        return (o[0] + s["dist"] * math.cos(a), o[1] + s["dist"] * math.sin(a))
    if "dist" in s or "angles" in s:
        rule = s.get("dist") or s["angles"]
        _need(len(rule) == 2, f"Point {name} needs {'distances from' if 'dist' in s else 'angles at'} exactly two points.")
        (a, va), (b, vb) = rule.items()
        d = math.dist(at[a], at[b])
        if "dist" in s:
            _need(d > 0 and va + vb >= d - 1e-9 and abs(va - vb) <= d + 1e-9, f"No point is {_n(va)} from {a} and {_n(vb)} from {b}: they are {_n(d)} apart.")
            x = (d * d + va * va - vb * vb) / (2 * d)
            return offset(at[a], at[b], d, x, math.sqrt(max(0, va * va - x * x)) * side)
        _need(d > 0 and va > 0 and vb > 0 and va + vb < 180, f"Angles of {_n(va)} at {a} and {_n(vb)} at {b} do not make a triangle.")
        r = d * math.sin(math.radians(vb)) / math.sin(math.radians(180 - va - vb))
        return offset(at[a], at[b], d, r * math.cos(math.radians(va)), r * math.sin(math.radians(va)) * side)
    if "foot" in s:
        a, b, f = at[s["on"][0]], at[s["on"][1]], at[s["foot"]]
        d = math.dist(a, b)
        _need(d, f"{''.join(s['on'])} has no length.")
        return along(a, b, ((f[0] - a[0]) * (b[0] - a[0]) + (f[1] - a[1]) * (b[1] - a[1])) / (d * d))
    if "on" in s:
        return along(at[s["on"][0]], at[s["on"][1]], s.get("at", 0.5))
    if "meet" in s:
        (a, b), (c, e) = s["meet"]
        A, B, C, E = at[a], at[b], at[c], at[e]
        den = (B[0] - A[0]) * (E[1] - C[1]) - (B[1] - A[1]) * (E[0] - C[0])
        _need(abs(den) >= 1e-9, f"Lines {a}{b} and {c}{e} do not cross.")
        return along(A, B, ((C[0] - A[0]) * (E[1] - C[1]) - (C[1] - A[1]) * (E[0] - C[0])) / den)
    c = _circle(name, s["circle"], fig)
    o, r, a = at[c["center"]], _radius(c, at), math.radians(s["at"])
    return (o[0] + r * math.cos(a), o[1] + r * math.sin(a))


def _angle(o: XY, a: XY, b: XY) -> float:
    d = abs(math.degrees(math.atan2(a[1] - o[1], a[0] - o[0]) - math.atan2(b[1] - o[1], b[0] - o[0])))
    return 360 - d if d > 180 else d


def _label(label: Any) -> float | None:
    """'5', '5 cm', '5√2', '5\\sqrt{2}' as a number. None for a letter or an expression."""
    s = re.sub(r"\\sqrt\{?(\d+(?:\.\d+)?)\}?", r"√\1", re.sub(r"[$\s]", "", str(label or "")))
    s = re.sub(r"(cm|mm|km|m|in|ft|units?)$", "", re.sub(r"\^?\{?\\circ\}?|°", "", s), flags=re.I)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)?(?:√(\d+(?:\.\d+)?))?", s)
    return None if not m or not (m[1] or m[2]) else float(m[1] or 1) * math.sqrt(float(m[2] or 1))


def _segment(s: Any) -> dict[str, Any]:
    return {"ends": s} if isinstance(s, list) else s


def _disagreements(fig: dict[str, Any], at: dict[str, XY]) -> list[str]:
    known = []
    for s in map(_segment, fig.get("segments") or []):
        n = _label(s.get("label"))
        if n:
            known.append(("".join(s["ends"]), math.dist(at[s["ends"][0]], at[s["ends"][1]]) / n, n))
    for c in fig.get("circles") or []:
        n = _label(c.get("label"))
        if n:
            known.append((f"the radius at {c['center']}", _radius(c, at) / n, n))
    k = known[0][1] if known else 0
    out = [f"{name} is labelled {_n(n)} but is drawn {_n(r * n / k)} long next to {known[0][0]}." for name, r, n in known if k and abs(r / k - 1) > 0.02]
    for a in fig.get("angles") or []:
        real = _angle(at[a["at"]], at[a["from"]], at[a["to"]])
        real = 360 - real if a.get("reflex") else real
        says = 90.0 if a.get("right") else _label(a.get("label"))
        if says is not None and abs(says - real) > 1:
            out.append(f"Angle {a['from']}{a['at']}{a['to']} is {'marked as a right angle' if a.get('right') else f'labelled {_n(says)}'} but measures {_n(real)} degrees.")
    return out


def _geometry(f: dict[str, Any]) -> None:
    at = solve(f)

    def has(n: Any, what: str) -> None:
        _need(n in at, f"{what} uses {n}, which is not a point in the figure.")

    for s in map(_segment, f.get("segments") or []):
        _need(isinstance(s, dict) and isinstance(s.get("ends"), list) and len(s["ends"]) == 2, "A segment needs two ends.")
        for n in s["ends"]:
            has(n, f"Segment {''.join(map(str, s['ends']))}")
    for c in f.get("circles") or []:
        _radius(c, at)
    for p in f.get("polygons") or []:
        _need(isinstance(p, dict) and isinstance(p.get("points"), list) and len(p["points"]) > 2, "A polygon needs three points or more.")
        for n in p["points"]:
            has(n, "A polygon")
    for a in f.get("angles") or []:
        for n in (a.get("at"), a.get("from"), a.get("to")):
            has(n, "An angle")
    for m in f.get("marks") or []:
        has(m.get("point"), "A mark")
    for lb in f.get("labels") or []:
        if isinstance(lb.get("at"), str):
            has(lb["at"], "A label")
    _need(f.get("view") or f.get("circles") or len(set(at.values())) > 1, "All the points are in the same place.")
