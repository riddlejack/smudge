"""A small made-up exam: two topics and seven sub-topics, five of them with their own lesson. Tea also has a lesson for the whole topic; Knots has none."""
import json
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from smudge import bank, exams, moved

EXAM = "madeup"
SUBS = {"m.tea": [("green", "Green tea"), ("black", "Black tea"), ("oolong", "Oolong"), ("white", "White tea")], "m.knots": [("loops", "Loops"), ("hitches", "Hitches"), ("splices", "Splices")]}
NAMES = {"m.tea": "Tea", "m.knots": "Knots"}
OWN = ["m.tea.green", "m.tea.black", "m.tea.oolong", "m.knots.loops", "m.knots.hitches"]
EACH = 10


def qid(scope, k):
    return f"mu-{scope.removeprefix('m.').replace('.', '-')}-{k:02}"


def question(type_, sub, name, k):
    what = ["steep", "cut", "store", "test", "name", "judge", "mend", "sort", "weigh", "check"][k]
    return {"id": qid(f"{type_}.{sub}", k), "exam": EXAM, "section": "m", "type": type_, "subtype": sub, "skills": [], "difficulty": 1 + k % 4, "difficulty_basis": "guess", "response": {"kind": "one"},
            "stem": f"{name}: which rule tells you how to {what} it first?", "passage": None, "focus": None, "figure": None,
            "choices": [{"id": x, "text": f"Rule {x} of {what}ing"} for x in "ABCD"], "key": "ABCD"[k % 4],
            "explanation": {"key_step": f"Rule {'ABCD'[k % 4]} is about how to {what} it.", "trap": "The other rules come later.", "full": f"To {what} it comes first.", "per_choice": {x: "This one comes later." for x in "ABCD" if x != "ABCD"[k % 4]}, "refs": []},
            "source": {"name": "Made up", "origin": "original"}, "key_origin": {"method": "computed", "detail": "made up"}, "family": f"{type_}.{sub}.{k}"}


def step(k):
    return {"ask": f"What do you look at in step {k + 1}?", "options": ["The rule", "The order", "The name"], "answer": k % 3, "say": "That is where the answer is."}


def lesson(scope, name, ids):
    return {"scope": scope, "idea": f"{name}: the rule that comes first is the one to pick.", "steps": ["Find the job", "Name the rule", "Check the order"],
            "worked": {"question": ids[0], "steps": [f"The job in this {name.lower()} question is in the last few words.", "One rule names that job.", "It comes before the rest."]},
            "faded": [{"question": i, "steps": [step(k) for k in range(3)]} for i in ids[1:3]]}


def study():
    subs = {f"{t}.{u}": n for t, us in SUBS.items() for u, n in us}
    return {"format": 1, "ways": {t: ["lesson", "spot", "tutor"] for t in SUBS}, "cards": [],
            "spots": [{"scope": "m.tea", "ask": "Which tea is this?", "items": [{"id": f"mu-s-tea-{k}", "text": f"Tea note {k}", "answer": SUBS["m.tea"][k % 4][0], "why": "The leaf says so."} for k in range(16)]},
                      *({"scope": s, "ask": "First or later?", "options": [{"id": "first", "name": "First"}, {"id": "later", "name": "Later"}],
                         "items": [{"id": f"mu-s-{s[2:].replace('.', '-')}-{k}", "text": f"{subs[s]} note {k}", "answer": ("first", "later")[k % 2], "why": "The order says so."} for k in range(14)]} for s in ("m.tea.green", "m.knots.loops", "m.knots.hitches"))],
            "lessons": [*(lesson(s, subs[s], [qid(s, k) for k in range(3)]) for s in reversed(OWN)), lesson("m.tea", "Tea", [qid("m.tea.white", 0), qid("m.tea.green", 9), qid("m.tea.black", 9)])]}


def write(root, pack=None):
    """The exam's folder and its bank under `root`. Returns (exams, bank)."""
    e, b = Path(root) / "exams" / EXAM, Path(root) / "bank" / EXAM
    e.mkdir(parents=True, exist_ok=True), b.mkdir(parents=True, exist_ok=True)
    put = lambda p, d: p.write_text(json.dumps(d), encoding="utf-8")  # noqa: E731
    base = json.loads((exams.Path(exams.__file__).parent / "data" / "exams" / "sie" / "exam.json").read_text(encoding="utf-8"))
    put(e / "exam.json", base | {"id": EXAM, "name": "Made up", "full_name": "A made-up exam", "aliases": [], "missing": [], "know": [], "start": [], "sections": [
        {"id": "m", "name": "Made up", "short": "Made up", "scored_sections": 1, "questions_per_section": 40, "scored_questions_per_test": 40, "minutes": 40, "seconds_per_question": 60, "blocks": [{"name": "Made up", "questions": 40, "minutes": 40}], "tools": []}]})
    put(e / "types.json", {"types": [{"id": t, "section": "m", "name": NAMES[t], "test_weight": w} for t, w in (("m.tea", 25), ("m.knots", 15))]})
    put(e / "subtypes.m.json", {t: [{"id": u, "name": n} for u, n in us] for t, us in SUBS.items()})
    put(e / "causes.json", {"stages": ["reading"], "causes": [{"id": "RULE", "label": "Did not know the rule", "stage": "reading", "sections": ["m"], "description": "New or forgotten."}]})
    (e / "sources.md").write_text("Made up.", encoding="utf-8")
    put(e / "study.json", pack or study())
    put(b / "one.json", {"format": 1, "pack": "madeup-1", "exam": EXAM, "title": "Made up", "licence": "CC BY 4.0", "passages": [], "items": [question(t, u, n, k) for t, us in SUBS.items() for u, n in us for k in range(EACH)]})
    return e.parent, b.parent


@contextmanager
def shipped(root, pack=None):
    """Only this exam is in the app."""
    e, b = write(root, pack)
    (e.parent / "shown.json").write_bytes((exams.BUILTIN_EXAMS_DIR.parent / "shown.json").read_bytes())
    with mock.patch.object(exams, "BUILTIN_EXAMS_DIR", e), mock.patch.object(moved, "BUILTIN_EXAMS_DIR", e), mock.patch.object(bank, "BANK_DIR", b):
        yield
