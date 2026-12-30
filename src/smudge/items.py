"""One question: its shape, its identity, how an answer is graded, and what the page may see. The shape is in docs/ITEMS.md.

Everything that makes, imports, deals or shows a question goes through here, so a rule lives in one place.
"""
from __future__ import annotations

import hashlib
import json
import re
from fractions import Fraction
from typing import Any

from smudge.exams import ExamPack

RESPONSES = ("one", "many", "number", "blanks", "grid", "form", "text")
ORIGINS = ("original", "official", "generated", "logged")
KEY_METHODS = ("computed", "blind_solves", "publisher", "site", "model", "student")
DIFFICULTY_BASES = ("guess", "model", "students", "publisher")
PASSAGE_KINDS = ("prose", "paired", "tabs")
FIGURE_KINDS = ("mermaid", "geometry", "plot", "chart", "table", "numberline", "venn", "argument", "steps", "svg")
ITEM_FIELDS = {
    "id", "exam", "section", "type", "subtype", "skills", "difficulty", "difficulty_basis", "response", "directions", "stem", "passage", "focus",
    "figure", "choices", "key", "explanation", "source", "key_origin", "family", "variant",
}
PASSAGE_FIELDS = {"id", "exam", "kind", "title", "body", "parts", "figure", "source"}
_ID = re.compile(r"[a-z0-9][a-z0-9._-]{2,99}")
_CHOICE = re.compile(r"[A-Za-z0-9]{1,4}")


# ---- identity ----
def _norm(t: Any) -> str:
    """Lower case, no tags, spaces, quotes or sentence punctuation. Signs stay: x - y and x + y are different questions."""
    s = re.sub(r"</?[a-z][^>]*>", " ", str(t or "").lower()).replace("\u2212", "-")
    s = re.sub(r"(?<=[a-z]{2})[-\u2010-\u2015](?=[a-z]{2})", "", s)
    return re.sub(r"[\s\"'\u2018-\u201d`,;:?!$]|\.(?!\d)", "", s)


def content_hash(item: dict[str, Any], passage_body: str = "") -> str:
    """The same question under any id. Choices are sorted, so a reshuffled copy still matches."""
    choices = [c["text"] for c in item.get("choices") or []]
    for s in (item.get("response") or {}).get("slots") or []:
        choices += [c["text"] for c in s.get("choices") or []] or [s.get("label", "")]
    fig = json.dumps(item["figure"], sort_keys=True) if item.get("figure") else ""
    parts = [_norm(passage_body), _norm(item.get("stem")), *sorted(map(_norm, choices)), fig]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def family_of(item: dict[str, Any], passage_body: str = "") -> str:
    """t:<template> when the item names one, h:<hash> for its text, i:<id> when there is too little text to be sure."""
    if item.get("family"):
        f = str(item["family"])
        return f if f[:2] in ("t:", "h:", "i:") else f"t:{f}"
    if len(_norm(item.get("stem"))) < 12 and not item.get("figure") and not item.get("passage"):
        return f"i:{item['id']}"
    return f"h:{content_hash(item, passage_body)}"


# ---- grading ----
def parse_number(raw: Any) -> Fraction | None:
    """'3/4', '1,200', '$5', '.75', '12%' -> exact value. None when it is not a number."""
    s = re.sub(r"[\s,$%]", "", str(raw if raw is not None else "")).replace("\u2212", "-")
    if not re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)(/[+-]?(\d+(\.\d*)?|\.\d+))?", s):
        return None
    top, _, bottom = s.partition("/")
    try:
        return Fraction(top) / Fraction(bottom) if bottom else Fraction(top)
    except ZeroDivisionError:
        return None


def is_blank(given: Any) -> bool:
    return given is None or given == "" or given == [] or given == {}


def _loss(raw: Any) -> str:
    """Accountants write a negative as (120,000)."""
    return re.sub(r"^\s*\$?\s*\(([^()+-]+)\)\s*$", r"-\1", str(raw))


def grade(item: dict[str, Any], given: Any) -> tuple[bool | None, dict[str, bool]]:
    """(right or wrong, per slot). None when there is no key, no answer, or nothing to grade. All or nothing, as on the real tests."""
    key, kind = item.get("key"), (item.get("response") or {}).get("kind", "one")
    if key is None or kind == "text" or is_blank(given):
        return None, {}
    if kind == "one":
        return str(given).strip().upper() == str(key).strip().upper(), {}
    if kind == "many":
        g = given if isinstance(given, list) else re.split(r"[,\s]+", str(given).strip())
        return {str(x).upper() for x in g} == {str(x).upper() for x in key}, {}
    if kind == "number":
        g, want = parse_number(given), parse_number(key["value"])
        if g is None or want is None:
            return False, {}
        ok = abs(g - want) <= Fraction(str(key.get("tolerance") or 0)) or any(g == parse_number(a) for a in key.get("accept") or [])
        return ok, {}
    if not isinstance(given, dict):
        return False, {}
    if kind == "form":                                  # each row is typed or picked. Right only when every row is, but the page shows each
        typed = {s["id"] for s in item["response"]["slots"] if not s.get("choices")}
        parts = {slot: bool(not is_blank(given.get(slot)) and (grade({"key": want, "response": {"kind": "number"}}, _loss(given.get(slot)))[0] if slot in typed
                 else str(given.get(slot)).upper() == str(want).upper())) for slot, want in key.items()}
    else:
        parts = {slot: str(given.get(slot, "")).upper() == str(want).upper() for slot, want in key.items()}
    return all(parts.values()), parts


# ---- what the page may see ----
def public(item: dict[str, Any]) -> dict[str, Any]:
    """The question without its key, explanation or key source. The only shape sent before an answer is checked."""
    return {k: v for k, v in item.items() if k not in ("key", "explanation", "key_origin", "variant")}


def reveal(item: dict[str, Any]) -> dict[str, Any]:
    return {"key": item.get("key"), "explanation": item.get("explanation") or {}, "key_origin": item.get("key_origin") or {}, "source": item.get("source") or {}}


# ---- checking ----
def _choices(raw: Any, where: str, out: list[str], punctuation: bool = False) -> list[str]:
    if not isinstance(raw, list) or not 2 <= len(raw) <= 12:
        out.append(f"{where}: needs 2 to 12 choices")
        return []
    ids = []
    for c in raw:
        if not isinstance(c, dict) or not _CHOICE.fullmatch(str(c.get("id", ""))) or not str(c.get("text", "")).strip() or set(c) - {"id", "text"}:
            out.append(f"{where}: each choice is {{id, text}}, id 1 to 4 letters or digits, got {str(c)[:80]}")
            return []
        ids.append(str(c["id"]))
    if len(set(ids)) != len(ids):
        out.append(f"{where}: two choices share an id")
    if len({" ".join(c["text"].split()) if punctuation else _norm(c["text"]) for c in raw}) != len(raw):
        out.append(f"{where}: two choices say the same thing")
    return ids


def _figure(raw: Any, where: str, out: list[str]) -> None:
    if raw is None:
        return
    if not isinstance(raw, dict) or raw.get("kind") not in FIGURE_KINDS:
        out.append(f"{where}: kind must be one of {', '.join(FIGURE_KINDS)}")


def _source(raw: Any, where: str, out: list[str]) -> None:
    if not isinstance(raw, dict) or not raw.get("name") or raw.get("origin") not in ORIGINS:
        out.append(f"{where}: needs name and origin ({', '.join(ORIGINS)})")
    elif raw["origin"] == "original" and not raw.get("licence"):
        out.append(f"{where}: an original question needs a licence")


def check_passage(p: Any, pack: ExamPack) -> list[str]:
    out: list[str] = []
    if not isinstance(p, dict) or not _ID.fullmatch(str(p.get("id", ""))):
        return [f"passage id must be lower case letters, digits, dots and dashes: {str(p)[:60]}"]
    if set(p) - PASSAGE_FIELDS:
        out.append(f"unknown fields: {', '.join(sorted(set(p) - PASSAGE_FIELDS))}")
    if p.get("exam") != pack.id:
        out.append(f"exam must be {pack.id!r}")
    if p.get("kind", "prose") not in PASSAGE_KINDS:
        out.append(f"kind must be one of {', '.join(PASSAGE_KINDS)}")
    parts = p.get("parts") or []
    if p.get("kind") in ("paired", "tabs") and len(parts) < 2:
        out.append("paired and tabs passages need two or more parts")
    if any(not isinstance(x, dict) or not x.get("id") or not x.get("label") or not (x.get("body") or x.get("figure")) for x in parts):
        out.append("each part is {id, label, body, figure?}")
    if not parts and not str(p.get("body") or "").strip():
        out.append("body is empty")
    _figure(p.get("figure"), "figure", out)
    _source(p.get("source"), "source", out)
    return out


def check_item(item: Any, pack: ExamPack, passages: dict[str, dict[str, Any]] | None = None) -> list[str]:
    """Every problem in plain words. Empty means the item may be dealt."""
    out: list[str] = []
    if not isinstance(item, dict):
        return ["not an object"]
    if not _ID.fullmatch(str(item.get("id", ""))):
        out.append("id must be 3 to 100 lower case letters, digits, dots and dashes")
    if set(item) - ITEM_FIELDS:
        out.append(f"unknown fields: {', '.join(sorted(set(item) - ITEM_FIELDS))}")
    if item.get("exam") != pack.id:
        out.append(f"exam must be {pack.id!r}")
    t = pack.type_by_id.get(str(item.get("type")))
    if not t:
        out.append(f"type {item.get('type')!r} is not in exams/{pack.id}/types.json")
    else:
        if item.get("section") != t["section"]:
            out.append(f"type {t['id']} belongs to section {t['section']!r}")
        if item.get("subtype") and item["subtype"] not in {s["id"] for s in t.get("subtypes") or []}:
            out.append(f"subtype {item['subtype']!r} is not in exams/{pack.id}/subtypes.{t['section']}.json")
    if item.get("difficulty") not in pack.difficulty_levels:
        out.append(f"difficulty must be one of {list(pack.difficulty_levels)}")
    if item.get("difficulty_basis", "guess") not in DIFFICULTY_BASES:
        out.append(f"difficulty_basis must be one of {', '.join(DIFFICULTY_BASES)}")
    if not isinstance(item.get("skills", []), list):
        out.append("skills must be a list")
    if not str(item.get("stem") or "").strip():
        out.append("stem is empty")
    _figure(item.get("figure"), "figure", out)
    _source(item.get("source"), "source", out)
    p = item.get("passage")
    body = None
    if p is not None:
        if passages is None or p not in passages:
            out.append(f"passage {p!r} is not in this pack")
        else:
            body = "\n".join([passages[p].get("body") or "", *(x.get("body") or "" for x in passages[p].get("parts") or [])])
    if item.get("focus") and (body is None or f"]{{#{item['focus']}}}" not in body):
        out.append(f"focus {item['focus']!r}: the passage has no [text]{{#{item['focus']}}}")

    r = item.get("response") or {}
    kind, key = r.get("kind"), item.get("key")
    if kind not in RESPONSES:
        return [*out, f"response.kind must be one of {', '.join(RESPONSES)}"]
    ids: list[str] = []
    if kind in ("one", "many", "grid"):
        # ACT English and SAT Writing ask about commas: there, "trees, and" and "trees; and" are different answers.
        ids = _choices(item.get("choices"), "choices", out, punctuation=item.get("section") in ("english", "rw"))
    elif item.get("choices"):
        out.append(f"a {kind} question has no top-level choices")
    if kind == "one" and key not in ids:
        out.append(f"key {key!r} is not a choice")
    if kind == "one" and r.get("in_passage") and body is not None and any(str(c.get("text")) not in body for c in item.get("choices") or [] if isinstance(c, dict)):
        out.append("in_passage: every choice must be exact text from the passage")
    if kind == "many":
        if not isinstance(key, list) or not key or not set(key) <= set(ids) or len(set(key)) != len(key):
            out.append(f"key must be a list of choices, got {key!r}")
        elif r.get("pick") and len(key) != r["pick"]:
            out.append(f"pick is {r['pick']} but the key has {len(key)}")
    if kind == "number":
        if not isinstance(key, dict) or parse_number(key.get("value")) is None or set(key) - {"value", "accept", "tolerance"}:
            out.append("key must be {value, accept?, tolerance?} and value a number written as text")
        elif not isinstance(key["value"], str):
            out.append("key.value must be text, so 0.1 stays exact")
        if r.get("form", "decimal") not in ("decimal", "fraction"):
            out.append("response.form is decimal or fraction")
    if kind in ("blanks", "grid"):
        slots = r.get("slots") or []
        sids = [s.get("id") for s in slots if isinstance(s, dict)]
        if not slots or len(sids) != len(slots) or len(set(sids)) != len(sids) or not all(sids):
            out.append("response.slots must be a list with unique ids")
        elif not isinstance(key, dict) or set(key) != set(sids):
            out.append("key must name one choice for every slot")
        else:
            for s in slots:
                own = _choices(s.get("choices"), f"slot {s['id']}", out) if kind == "blanks" else ids
                if key[s["id"]] not in own:
                    out.append(f"slot {s['id']}: key {key[s['id']]!r} is not a choice")
                if kind == "blanks" and "{{" + s["id"] + "}}" not in str(item.get("stem")):
                    out.append(f"the stem has no {{{{{s['id']}}}}}")
                if kind == "grid" and not s.get("label"):
                    out.append(f"slot {s['id']} needs a label")

    if kind == "form":
        slots = r.get("slots") or []
        if not 2 <= len(slots) <= 12 or len({s.get("id") for s in slots}) != len(slots) or not all(s.get("id") and s.get("label") for s in slots):
            out.append("a form has 2 to 12 rows, each {id, label, choices?, before?, after?}, with unique ids")
        elif not isinstance(key, dict) or set(key) != {s["id"] for s in slots}:
            out.append("key must have one answer for every row")
        else:
            for s in slots:
                k = key[s["id"]]
                if s.get("choices"):
                    if k not in _choices(s["choices"], f"row {s['id']}", out, punctuation=True):
                        out.append(f"row {s['id']}: key {k!r} is not a choice")
                elif not isinstance(k, dict) or not isinstance(k.get("value"), str) or parse_number(k["value"]) is None or set(k) - {"value", "accept", "tolerance"}:
                    out.append(f"row {s['id']}: key must be {{value, accept?, tolerance?}} and value a number written as text")

    if kind == "text":
        return out
    ex = item.get("explanation") or {}
    if not isinstance(ex, dict) or not ex.get("key_step") or not ex.get("full"):
        out.append("explanation needs key_step and full")
    elif set(ex) - {"key_step", "trap", "full", "per_choice", "refs"}:
        out.append("explanation has unknown fields")
    for x in ex.get("refs") or [] if isinstance(ex, dict) else []:
        if not isinstance(x, dict) or set(x) != {"name", "url", "read"} or not re.match(r"https?://", str(x["url"])) or not re.fullmatch(r"\d{4}-\d\d-\d\d", str(x["read"])):
            out.append("explanation.refs: each is {name, url, read}, read a day as YYYY-MM-DD")
    ko = item.get("key_origin") or {}
    if ko.get("method") not in KEY_METHODS or not ko.get("detail"):
        out.append(f"key_origin needs method ({', '.join(KEY_METHODS)}) and detail")
    return out
