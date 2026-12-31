"""What to do now, and week by week to test day. Worked out from the record as it stood on Monday, so a week's plan does not shift under the student."""
from __future__ import annotations

import json
import math
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any, NamedTuple

from smudge import sets, shape, study, ways, ways_run
from smudge.deal import HOLD, Bank
from smudge.official import catalogue
from smudge.record import Record

MET = 10                             # answers before a beginner has met a topic: as many as make a rate
MOST = 5                             # topics to meet in one week, when the test is close
SECTION_REST = timedelta(days=2)       # between one timed section and the next that leads a day
FEW = 5                              # fewer new questions than this are not a day's work
FULL = 3                             # weeks from a full test of ours to the real one: time left to mend what it shows
MIXED = (5, 10, 20)                  # sizes of a week's mixed set, as Build your own set offers them, where whole timed sections would eat the full test
DRILLS = .6                         # the part of the new questions that drills get. Timed sections need the rest
WORDS = 20                          # a sitting of words


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def minutes(n: float, seconds: float) -> int:
    """n questions with time to read each explanation, to the nearest 5 minutes."""
    return max(5, 5 * round(n * seconds * 1.3 / 300))


def ranked(rec: Record, at: date) -> list[str]:
    """Topics that are not closed, dearest first, as of the start of that day. A beginner first meets the ones the rest is built on, in the order the exam's file gives."""
    start = datetime.fromisoformat(rec.midnight(at)).astimezone(timezone.utc)
    optional = {s["id"] for s in rec.pack.sections if s.get("optional")}
    open_ = {c["type_id"]: c["answers"] for c in rec.ledger_at(start)["types"] if c["state"] != "secure" and (c["section"] not in optional or c["answers"])}
    basics = [s for s in rec.pack.start if open_.get(s, MET) < MET] if rec.profile.get("stage") == "starting" else []
    return [*basics, *(s for s in open_ if s not in basics)]


def _fair(rec: Record, bank: Bank, kept: Counter) -> tuple[dict[str, int], Counter, list[float]]:
    """(new questions a topic can give to drills, counted on Monday, first tries since on questions from here, [what is left for timed sections]). The plan shares out what there is, so no question is promised twice.
    kept: what a full test needs of each topic. Nothing else gets those."""
    a = rec.midnight(monday(rec.today))
    got = Counter(r["qtype"] for r in rec.rows if r["ours"] and r["answered_at"] >= a and r["first_sight"])
    stock = {t["id"]: math.ceil(max(0, bank.count(t["id"]) + got[t["id"]] - kept[t["id"]]) * DRILLS) for t in rec.pack.types}
    return stock, got, [bank.count(None, "test") + sum(got.values()) - sum(kept.values()) - sum(stock.values())]


class Own(NamedTuple):
    """The full test the plan builds from our own questions, for an exam whose makers give none away."""
    week: int                        # weeks from now. -1: the test is too close for one
    taken: bool                      # already, this week
    built: bool                      # and waiting: it holds its own questions
    kept: Counter                    # the new questions of each topic that nothing else gets
    unmet: set[str]                  # topics not answered before this week
    lessons: Counter                 # lessons of each topic nobody has opened. Both are used up as the weeks go


def _own_test(rec: Record, left: int | None) -> Own | None:
    """None when there is none to plan: official ones exist, the last one was before this week, or too few questions are left."""
    if not left or not rec.pack.full_test or catalogue.WEEKS.get(rec.pack.id) or _theirs(rec)[0]:
        return None
    done, built, start = [], False, monday(rec.today)
    for t in rec.con.execute("SELECT id, sections_json FROM tests WHERE exam_id = ? AND id LIKE 'own-%'", (rec.pack.id,)):
        ran = [r["started_at"] for r in rec.con.execute("SELECT started_at FROM sections WHERE test_id = ? AND state = 'done'", (t["id"],))]
        if len(ran) >= len(json.loads(t["sections_json"])):
            done.append(max(ran))
        else:
            built = True
    unmet = {t["id"] for t in rec.pack.types} - {r["qtype"] for r in rec.rows if r["day"] < start}
    did = ways_run.lessons_done(rec)
    lessons = Counter(ways.topic_of(rec.pack, x["scope"]) for x in ways.pack_of(rec.pack.id)["lessons"] if x["scope"] not in did)
    if done:
        return Own(0, True, True, Counter(), unmet, lessons) if max(done) >= rec.midnight(start) else None
    week = max(0, left - FULL, min(left - 1, math.ceil(len(unmet) / 4)))                          # every topic is met first
    kept = Counter() if built else ways_run.test_needs(rec)
    if not built and (not kept or len(unmet) > MOST * week):
        return Own(-1, False, False, Counter(), unmet, lessons) if kept else None
    return Own(week, False, built, kept, unmet, lessons)


def _taken(rec: Record, name: str) -> bool:
    return bool(rec.con.execute("SELECT 1 FROM scores WHERE exam_id = ? AND name = ? UNION SELECT 1 FROM sections x JOIN tests t ON t.id = x.test_id WHERE t.name = ? AND x.state = 'done'", (rec.pack.id, name, name)).fetchone())


def _official(rec: Record, k: int, left: int | None) -> str | None:
    """The free official test this week is for."""
    return next((name for w, name in catalogue.WEEKS.get(rec.pack.id, ()) if (k == w if w >= 0 else left == -w and k > 0)), None)


def _part(rec: Record, start: date, k: int) -> float:
    """How much of a week is theirs: from the day they set up, and never past the test."""
    began, ends = rec.profile.get("onboarded_at"), rec.profile.get("test_date")
    if k or not began or rec.rows and min(r["day"] for r in rec.rows) < start:
        return 1
    first, last = max(start, datetime.fromisoformat(began.replace("Z", "+00:00")).astimezone(rec.tz).date()), start + timedelta(days=6)
    if ends and date.fromisoformat(ends) >= rec.today:
        last = min(last, date.fromisoformat(ends) - timedelta(days=1))
    return min(1, max(1, (last - first).days + 1) / 7)


def _week(rec: Record, start: date, k: int, left: int | None, weeks: int, order: list[str], stock: dict[str, int], got: Counter, clock: list[float], theirs: list[float], lessons: set[str], has_words: bool, redo: int, full: Own | None = None, sims: int | None = None) -> dict[str, Any]:
    """One week, taking its new questions out of `stock`. k: weeks from now. left: weeks from it to the test. weeks: how many there are to share the questions over, this one included.
    theirs: [timed sections the makers offer that nothing here has named yet]. lessons: topics to teach before they are drilled. Both are used up as the weeks go.
    full: our own full test, for an exam that has one to plan. sims: simulations left to do before those it needs. None when the exam has none."""
    a, b = rec.midnight(start), rec.midnight(start + timedelta(days=7))
    rows = [r for r in rec.dated if a <= r["answered_at"] < b] if k <= 0 else []
    done_sections = rec.con.execute("SELECT count(*) FROM sections x JOIN sets s ON s.id = x.set_id WHERE s.exam_id = ? AND x.state = 'done' AND x.started_at >= ? AND x.started_at < ?", (rec.pack.id, a, b)).fetchone()[0]
    if left == 0:
        title, topics, timed = "Test week", 0, 1
    elif left is not None and left <= 4 and k > -1:
        title, topics, timed = "Timed sections", 2, 2
    elif not rows and not rec.rows and k == 0:
        title, topics, timed = ("Start with the basics" if rec.profile.get("stage") == "starting" and rec.pack.start else "See where you stand") if any(stock.values()) else "Log what you do", 3, 0
    else:
        title, topics, timed = "Close the biggest gaps", 3, 1
    if rec.short_of_time and timed == 1 and topics == 3 and k in (0, 1):                          # the clock costs more than the topics do
        title, topics, timed = "Work on your timing", 2, 2
    part = _part(rec, start, k)                             # someone who began on Saturday has two days of this week, not seven
    if part < 1:
        topics, timed = max(min(topics, 2), round(topics * part)), round(timed * part)            # two topics even then: a day on one alone is dull
    items, ahead = [], bool(full) and k >= 0 and bool(left)                                       # a week that leads to a full test of ours, or follows it
    if ahead:
        timed, (title, items) = 0, _toward(rec, start, k, left, weeks, title, part, order, stock, got, clock, full)
    elif k < 0:                                               # what was done, not what might have been planned
        for scope, n in Counter(r["qtype"] for r in rows if r["first_sight"]).most_common(3):
            items.append({"text": f"{rec.names(scope)}, {n} new", "done": True, "scope": scope})
    elif topics:
        pace = sum(s["seconds_per_question"] for s in rec.pack.sections) / len(rec.pack.sections)
        most = float(rec.profile.get("hours_per_week") or 8) * 1800 / (pace + 60)            # half the hours on new questions, a minute to review each
        week = max(FEW, part * min(most, max(FEW * topics, sum(stock.values()) / weeks)))
        turn = k * topics % max(1, len(order))
        for scope in [s for s in order[turn:] + order[:turn] if stock[s] >= min(FEW, max(stock.values()))][:topics]:
            n = min(stock[scope], max(FEW, round(week / topics)))
            if n:
                stock[scope] -= n
                items.append({"text": f"{rec.names(scope)}, {'a lesson and ' if scope in lessons else ''}{n} new", "done": k == 0 and got[scope] >= n, "scope": scope, "n": n})
                lessons.discard(scope)
    if k >= 0 and left != 0 and sims is not None:              # half the score on some exams, so never left to the full test alone
        did = rec.con.execute("SELECT count(*) FROM answers a JOIN questions q ON q.id = a.question_id WHERE q.exam_id = ? AND json_extract(q.response_json, '$.kind') = 'form' AND a.answered_at >= ? AND a.answered_at < ?",
                              (rec.pack.id, a, b)).fetchone()[0] if k == 0 else 0
        if did or k < sims:
            items.append({"text": "One simulation", "done": bool(did)})
    if rec.rows or any(stock.values()) or items:
        items.append({"text": "Redo misses when they are due", "done": k < 0 or k == 0 and bool(rows) and not redo})
    elif k == 0:
        items.append({"text": "Ten answers from any book, site or class", "done": False})
    if timed:
        size = sum(x["blocks"][0]["questions"] for x in rec.pack.sections) / len(rec.pack.sections)
        if left is not None and k > 0 and clock[0] // size + theirs[0] < _needed(left):          # too few for every week: keep them for the end, one a week
            timed = int(0 < left <= clock[0] // size + theirs[0])
        ours = done_sections >= timed or clock[0] >= (timed * size if k else sets.LEAST_TIMED)
        if timed and (ours or theirs[0] >= 1):                                                   # never one that is nowhere to be had
            timed = timed if ours else int(min(timed, theirs[0]))
            clock[0] -= timed * size if ours and k >= 0 else 0
            theirs[0] -= 0 if ours else timed
            s = "s" if timed > 1 else ""
            items.append({"text": f"{timed} timed section{s}" if ours else f"{timed} timed section{s} from an official test", "done": done_sections >= timed})
        elif title == "Timed sections":
            title = "Close the biggest gaps"
    if has_words:
        n = rec.con.execute("SELECT count(DISTINCT word_id) FROM word_reviews WHERE at >= ? AND at < ?", (a, b)).fetchone()[0] if k <= 0 else 0
        items.append({"text": f"100 {_unit(rec)}", "done": n >= 100})
    elif rec.pack.card()["knowledge"] and (cards := min(100, len(ways.pack_of(rec.pack.id)["cards"]))):       # facts to know by heart
        n = rec.con.execute("SELECT count(*) FROM study_cards WHERE exam_id = ? AND last_at >= ? AND last_at < ?", (rec.pack.id, a, b)).fetchone()[0] if k <= 0 else 0
        items.append({"text": f"{cards} cards", "done": n >= cards})
    if part * 7 > 2 and (test := _official(rec, k, left)):
        items.append({"text": f"{test}, free and official", "done": _taken(rec, test)})
    if rec.pack.essay and k == 1:
        items.append({"text": f"One practice essay, {rec.pack.essay['minutes']} min", "done": False})
    if left == 0:
        if last := (rec.pack.about or {}).get("last_week"):
            items.append({"text": last, "done": False})
        items.append({"text": "Rest the day before", "done": False})
    return {"start": start.isoformat(), "title": title, "now": k == 0, "items": items}


def _toward(rec: Record, start: date, k: int, left: int, weeks: int, title: str, part: float, order: list[str], stock: dict[str, int], got: Counter, clock: list[float], full: Own) -> tuple[str, list[dict[str, Any]]]:
    """(title, what to do) in a week that leads to a full test of ours, or follows it. Every topic is met before the test, in order. After that, drills and mixed sets share what the test leaves over."""
    items: list[dict[str, Any]] = []
    pace = sum(s["seconds_per_question"] for s in rec.pack.sections) / len(rec.pack.sections)
    pool, share = sum(stock.values()) + clock[0], max(1, weeks - (k <= full.week))
    room = part * min(pool / share, float(rec.profile.get("hours_per_week") or 8) * 1800 / (pace + 60))      # half the hours on new questions, a minute to review each
    before = full.week - k if k < full.week else left                                            # weeks to meet what is not met yet
    meet = [s for s in order if s in full.unmet and stock[s]]
    if meet:
        count = min(MOST, max(min(3, len(meet)), math.ceil(len(meet) / before)))
        count = max(min(2, count), round(count * part))
        turn, each = meet[:count], room / count
    else:
        rich = [s for s in order if stock[s] >= FEW]
        count = min(3, len(rich), int(room / 2 // FEW))
        at = k * count % max(1, len(rich))
        turn, each = (rich[at:] + rich[:at])[:count], room / 2 / max(1, count)
    if k == full.week:
        title, turn = "Full test", meet[:3]
    elif left <= 4:
        title = "Close the biggest gaps" if turn else "Mixed practice"
    elif not turn and k:
        title = "Mixed practice"
    for scope in turn:
        n = min(stock[scope], min(3 * FEW, max(FEW, int(each))))
        teach = min(full.lessons[scope], 4, math.ceil(sum(full.lessons.values()) / before / len(turn)))
        stock[scope] -= n
        room -= n
        full.lessons[scope] -= teach
        full.unmet.discard(scope)
        says = f"{'a lesson' if teach == 1 else f'{teach} lessons'} and " if teach else ""
        items.append({"text": f"{rec.names(scope)}, {says}{n} new", "done": k == 0 and got[scope] >= n, "scope": scope, "n": n})
    if not turn and (left_over := next((s for s in order if full.lessons[s]), None)):              # no drill this week, but a lesson nobody has named
        full.lessons[left_over] -= 1
        items.append({"text": f"{rec.names(left_over)}, a lesson", "done": False})
    if k == full.week:
        n, m = (sum(p["block"][x] for p in shape.test_parts(rec.pack)) for x in ("questions", "minutes"))
        return title, [*items, {"text": f"One full test, {n} questions in {_long(m)}", "done": full.taken}]
    spare = [n for n in MIXED if n <= room]
    if mixed := max(spare) if spare else MIXED[0] if not turn and pool >= MIXED[0] and k % 2 else 0:                # too few for every week: every other one
        clock[0] -= mixed
        while clock[0] < 0 and max(stock.values()):
            stock[max(stock, key=stock.__getitem__)] -= 1
            clock[0] += 1
        items.append({"text": f"{mixed} new questions, mixed, at the pace of the test", "done": False})
    if k == 0 and full.week > 0 and not full.built:                                               # built now, it keeps its questions out of everything else
        day = start + timedelta(days=7 * full.week)
        items.append({"text": f"Build your full test now and save it for the week of {day:%B} {day.day}", "done": False})
    if k == max(0, full.week - 1) and (sample := next((x["name"] for x in rec.pack.card()["links"] if x.get("free") and "sample" in x["name"].lower()), None)):
        items.append({"text": f"{sample}, free and official", "done": False})
    if rec.pack.card()["knowledge"]:                                                              # questions and cards of ours are not a course
        items.append({"text": "The next part of your main book or course", "done": False})
    return title, items


def _long(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return " ".join(x for x in (f"{h} hour{'s' if h > 1 else ''}" if h else "", f"{m} min" if m else "") if x)


def _a(test: str) -> str:
    """A test's name in a sentence: a LawHub PrepTest (there are several), the April 2025 test, Practice Test 1."""
    return f"a {test}" if test.endswith("PrepTest") else f"the {test}" if test.endswith(" test") else test


def _needed(left: int) -> int:
    """Timed sections from a week to the test, that week included: one a week, two in each of the last four, one in the week of the test."""
    return 1 + 2 * min(left, 4) + max(0, left - 4)


def _theirs(rec: Record) -> list[float]:
    """[how many timed sections the makers' own practice holds]. The exams whose tests we know have plenty; the others say so in their links."""
    return [math.inf if any(x["exam"] == rec.pack.id for x in catalogue.SOURCES) else sum(x.get("sections", 0) for x in rec.pack.card()["links"])]


def _to_teach(rec: Record) -> set[str]:
    """Topics with a lesson nobody has opened, for someone just starting or an exam of facts. Whoever has answers already is past that."""
    if rec.rows or not (rec.profile.get("stage") == "starting" or rec.pack.card()["knowledge"]):
        return set()
    return {t["id"] for t in rec.pack.types if ways_run.not_begun(rec, t["id"])}


def _unit(rec: Record) -> str:
    return "words" if rec.pack.id == "gre" else "cards"


def _words(rec: Record) -> bool:
    return bool(rec.con.execute("SELECT 1 FROM words WHERE exam_id = ? AND hidden_at IS NULL LIMIT 1", (rec.pack.id,)).fetchone())


def plan(rec: Record) -> dict[str, Any]:
    first = monday(rec.today)
    ends = date.fromisoformat(rec.profile["test_date"]) if rec.profile.get("test_date") else None
    if ends and ends < rec.today:
        return {"test_date": ends.isoformat(), "weeks": []}
    bank, order, words = sets.bank_of(rec), ranked(rec, first), _words(rec)
    n = min(40, (monday(ends) - first).days // 7 + 1) if ends else 8
    left = lambda k: (monday(ends) - first).days // 7 - k if ends else None  # noqa: E731
    a, b = rec.midnight(first - timedelta(days=7)), rec.midnight(first)
    before = [-1] if any(a <= r["answered_at"] < b for r in rec.dated) else []
    own = _own_test(rec, left(0))
    sims = (sets.next_simulation(rec, bank) or {}).get("left")
    (stock, got, clock), theirs, lessons = _fair(rec, bank, own.kept if own else Counter()), _theirs(rec), _to_teach(rec)
    redo, share = bank.count(None, "redo"), max(1, n - 1 if ends else n)                         # test week has no new ones
    return {"test_date": ends and ends.isoformat(), "weeks": [
        _week(rec, first + timedelta(days=7 * k), k, left(k), max(1, share - max(0, k)), order, stock, got, clock, theirs, lessons, words, redo, own, sims) for k in [*before, *range(n)]]}


# ---- today ----
def _set(rec: Record, scope: str, n: int, **kw: Any) -> dict[str, Any]:
    secs = rec.pack.section_budget_seconds(rec.names.section[scope])
    return {"id": f"set:{scope}", "kind": "set", "title": f"{n} new, {rec.names(scope)}", "meta": f"about {minutes(n, secs)} min, untimed", "button": "Start", "done": False,
            "start": {"intent": "new", "scope": scope, "n": n}} | kw


def _why(rec: Record, scope: str, left: int, planned: bool) -> str:
    """True or not said: a cost only with enough answers, `the most` only when it is, and no more answers asked for than there are."""
    if not planned:
        return "This week's sets are done. More, if you have the time."
    c, name = rec.cells[scope], rec.names(scope)
    cost, slow = c["own_misses_per_test"], c["clock_misses"]              # without the ones they get right when there is no clock: more of the topic does not win those back
    if cost is None:
        w = round(rec.pack.type_by_id[scope]["test_weight"])
        have = c["first_looks"]
        return f"{name} is about {w} question{'s' if w != 1 else ''} a test. " + (f"{c['need']} more answers show what it costs you." if have and left >= c["need"] else "" if have or rec.tally[scope][1] else "You have not tried it yet.")
    top = max((x["own_misses_per_test"] or 0) for x in rec.cells.values())
    about = f"about {cost:.0f} misses" if cost >= 1.5 else "about 1 miss" if cost >= .75 else "under 1 miss"
    return f"{name} costs you {'the most: ' if cost == top else ''}{about} a test{', not counting what you got right without the clock' if slow else ''}."


def _timed(rec: Record, bank: Bank, section: str) -> dict[str, Any] | None:
    """One timed section, if there are enough new questions to deal it in full."""
    b = rec.pack.section_by_id[section]["blocks"][0]
    if not shape.fill(bank, section, b, "today")[1]:
        return None
    return {"id": f"section:{section}", "kind": "section", "title": f"Timed {b['name']}", "meta": f"{b['questions']} questions, {b['minutes']} min", "button": "Start", "done": False, "section": {"section": section}}


def _short(rec: Record, section: str) -> str:
    o = rec.on_clock[section]
    return f"You missed {o['missed']} on the clock in {rec.pack.section_by_id[section]['name']}. Without it you got {o['knew'] if o['knew'] < o['missed'] else 'all'} of them right, so the clock is what to work on."


def _dearer(rec: Record, scope: str | None, instead: dict[str, dict[str, Any]]) -> str | None:
    """A topic that costs at least twice what `scope` does and has too few new questions for a set, but something else to do (`instead`). It should not lose its turn to a cheap one."""
    cost = lambda s: rec.cells[s]["own_misses_per_test"]  # noqa: E731
    top = max((s for s in instead if (cost(s) or 0) >= 1), key=lambda s: cost(s), default=None)
    if not top or not scope or top == scope:
        return top
    mine = cost(scope) if cost(scope) is not None else rec.cells[scope]["stake"]            # not known yet: the ledger's own guess
    return top if cost(top) >= 2 * mine else None


def _renewed(rec: Record, scope: str, n: int) -> dict[str, Any]:
    return _set(rec, scope, n, id=f"variant:{scope}", title=f"{n} with new numbers, {rec.names(scope)}", start={"intent": "variant", "scope": scope, "n": n})


def _learn(rec: Record, scope: str, meta: str) -> dict[str, Any]:
    top = ways_run.type_of(rec, scope)["id"]                                  # type: ignore[index]
    return {"id": f"learn:{scope}", "kind": "set", "title": f"Learn {rec.names(scope)}", "meta": meta, "button": "Open topic", "done": False, "to": f"/practice/{top}" + (f"/{scope[len(top) + 1:]}" if scope != top else "")}


def _without_new(rec: Record, bank: Bank, scope: str, lesson: bool) -> dict[str, Any] | None:
    """What to do in a topic with hardly any new questions: the misses that are due in it, else its questions with new numbers, else (`lesson`) a lesson of its never begun: the one for the sub-topic that costs the most.
    None when there is nothing, so a topic that is used up cannot sit at the top for days."""
    if n := min(10, bank.count(scope, "redo")):
        return {"id": f"redo:{scope}", "kind": "redo", "title": f"Redo {n} miss{'es' if n != 1 else ''}, {rec.names(scope)}", "meta": f"about {minutes(n, rec.pack.section_budget_seconds(rec.names.section[scope]))} min, untimed", "button": "Redo", "done": False,
                "start": {"intent": "redo", "scope": scope, "n": n}}
    if (n := min(10, bank.count(scope, "variant"))) >= FEW:
        return _renewed(rec, scope, n)
    if lesson and (x := ways_run.not_begun(rec, scope)):
        return _learn(rec, x["scope"], "a guided lesson: hardly any new questions are left here")
    return None


def today(rec: Record) -> dict[str, Any]:
    con, bank, day = rec.con, sets.bank_of(rec), rec.midnight(rec.today)
    opened = sets.open_sets(rec)
    held, firsts = sets.iso_utc(rec.now - HOLD), {r[0] for r in con.execute("SELECT id FROM sets WHERE intent = 'first'")} if not rec.rows else set()
    section = next((o for o in opened if o["timed"] and con.execute("SELECT state FROM sections WHERE set_id = ?", (o["id"],)).fetchone()[0] in ("running", "blind")), None)
    going = section or next((o for o in opened if not o["timed"] and 0 < o["left"] and o["opened_at"] > (rec.midnight(rec.today - timedelta(days=7)) if o["left"] < o["total"] else held) and o["id"] not in firsts), None)
    site = (rec.profile.get("site") or "").strip()
    logged = con.execute("SELECT 1 FROM answers WHERE exam_id = ? AND source != 'app' LIMIT 1", (rec.pack.id,)).fetchone()
    bring = {"id": "import", "kind": "import", "title": f"Bring in your {site} record" if site else "Bring in your record", "meta": "a file, or type a few results", "button": "Open", "done": False, "to": "/sources#record"}
    named = _official(rec, 0, None)
    official = {"id": "source", "kind": "source", "title": f"Take {_a(named)}" if named else "Get a free official test", "meta": "free, from the people who write the test", "button": "See tests", "done": False, "to": "/sources"}
    card = rec.pack.card()
    ready = any(s["exam"] == rec.pack.id for s in catalogue.SOURCES)          # tests we know how to fetch or name; other exams have only the links in their own file
    if not ready:
        official = official | {"title": f"See official practice from {card['body']['name']}" if card["body"] else "Official practice", "meta": "free" if any(x.get("free") for x in card["links"]) else "on their site", "button": "See it"} if card["links"] else None
    write = {"id": "write", "kind": "source", "title": "Have your AI write some questions", "meta": "a second AI checks each one, no person does", "button": "Open", "done": False, "to": "/settings?write=1"}
    fresh = bank.count(None)
    order = [s for s in ranked(rec, monday(rec.today))]
    to_go = (monday(date.fromisoformat(rec.profile["test_date"])) - monday(rec.today)).days // 7 if rec.days_left is not None and rec.days_left >= 0 else None
    own = _own_test(rec, to_go)
    stock, got, clock = _fair(rec, bank, own.kept if own else Counter())
    week = _week(rec, monday(rec.today), 0, to_go, 8 if to_go is None else max(1, min(39, to_go)), order, stock, got, clock, _theirs(rec), set(), False, 0, own, (sets.next_simulation(rec, bank) or {}).get("left"))
    have, planned = {s: bank.count(s) for s in order}, {i["scope"]: i["n"] - got[i["scope"]] for i in week["items"] if i.get("scope") and not i["done"]}
    done = Counter(r["qtype"] for r in rec.dated if r["answered_at"] >= day)
    tried = {t for t, n in done.items() if n >= FEW}                      # a set's worth: one stray answer is not today's work
    # reading leaves no answer to know it by, so a lesson leads only while the topic is fresh (new questions in the last three days) and nothing much was done today
    fresh_in = {r["qtype"] for r in rec.dated if r["first_sight"] and r["day"] >= rec.today - timedelta(days=3)} if sum(done.values()) < FEW else set()
    instead = {s: x for s in order if have[s] < FEW and s not in tried and (x := _without_new(rec, bank, s, s in fresh_in))}
    # this week's plan first, a topic not done today before one that was; past the plan, wherever most is left
    line = [*sorted(planned, key=lambda s: s in tried), *sorted((s for s in order if s not in planned), key=lambda s: (s in tried, -have[s]))]
    scope = next((s for s in line if have[s] >= FEW), None)               # one question is not a set, however dear the topic
    renew = None if scope else next((s for s in line if bank.count(s, "variant") >= FEW), None)
    if not scope and not renew:
        scope = next((s for s in line if have[s]), None)
    due = bank.count(None, "redo")
    redo = {"id": "redo", "kind": "redo", "title": f"Redo {min(10, due)} miss{'es' if due != 1 else ''}", "meta": f"{due} due, rested two days", "button": "Redo", "done": False, "start": {"intent": "redo", "n": min(10, due)}} if due else None

    cheap = None
    begun = con.execute("SELECT id FROM sets WHERE intent = 'first' AND scope IS NULL AND exam_id = ? AND closed_at IS NULL ORDER BY opened_at DESC", (rec.pack.id,)).fetchone()
    first = {"id": "first", "kind": "set", "title": "Your first set", "meta": "15 min, mixed", "button": "Start", "done": False} | ({"to": f"/set/{begun[0]}"} if begun else {"start": {"intent": "first"}})
    clock_ = con.execute("SELECT state, ended_at, deadline_at FROM sections WHERE set_id = ?", (section["id"],)).fetchone() if section else None
    blind = bool(clock_) and clock_["state"] == "blind"
    scored = (rec.pack.scale or {}).get("kind", "points") == "points"
    new_here = not rec.rows and rec.profile.get("stage") == "starting"
    learn = next((_learn(rec, x["scope"], "a guided lesson" if rec.pack.start else "a guided lesson on what is asked most") for s in [*rec.pack.start, *order] if (x := ways_run.not_begun(rec, s))), None) if new_here else None
    if going:
        main = {"id": f"go:{going['id']}", "kind": "continue", "title": going["title"], "meta": "your answers are in" if blind else f"{going['left']} left", "button": "Continue", "done": False, "to": f"/set/{going['id']}"}
        why = "The clock is running." if section and not blind else ("Time ran out. " if clock_["ended_at"] == clock_["deadline_at"] else "") + "Blind review is open." if blind else "You stopped part way." if going["left"] < going["total"] else "You opened this and have not started."
    elif not rec.rows and rec.profile.get("stage") == "site":
        main, why = bring, "Your answers so far show what costs you points."
    elif not rec.rows and rec.profile.get("stage") == "again" and scored and not con.execute("SELECT 1 FROM scores WHERE exam_id = ?", (rec.pack.id,)).fetchone():
        main, why = {"id": "score", "kind": "import", "title": "Add your last score", "meta": "a minute", "button": "Add it", "done": False, "to": "/progress#scores"}, "It is where you start from, and what the next one is measured against."
    elif not rec.rows and learn and rec.pack.start:                         # someone who knows the exam said where a beginner starts. Without that, being asked most is no reason to lead with it
        main, why = learn, "Where a beginner should start: how it works, before you are asked anything."
    elif not rec.rows and fresh:
        main = first
        why = "A few of everything. It shows where to begin."
    elif slow := next((s for s in rec.short_of_time if rec.on_clock[s]["last"] < sets.iso_utc(rec.now - SECTION_REST) and _timed(rec, bank, s)), None):
        main, why = _timed(rec, bank, slow), _short(rec, slow)            # type: ignore[assignment]
    elif dear := _dearer(rec, scope or renew, instead):
        main, why = instead[dear], _why(rec, dear, 0, True)
        cheap = scope and _set(rec, scope, min(10, max(FEW, planned.get(scope, 10)), have[scope]))
    elif scope:
        main, why = _set(rec, scope, min(10, max(FEW, planned.get(scope, 10)), have[scope])), _why(rec, scope, have[scope], bool(planned))
    elif renew:
        n = min(10, bank.count(renew, "variant"))
        main, why = _renewed(rec, renew, n), f"Every new question here is done. {_why(rec, renew, 0, True)}"
    elif redo:
        main, why = redo, "You have done every new question here."
    elif ready:
        main, why = official, "Real questions, free from the people who write the test."
    else:
        main = bring if site else bring | {"title": "Log your latest work" if logged else "Log practice from anywhere", "meta": "a book, a site, a class"}
        why = "There are no questions of ours for this exam. Log what you do elsewhere and see where your points go." if card["status"] == "outline" else "There are no new questions of ours for this exam. Log work from anywhere and see where your points go."
    more: list[dict[str, Any]] = [cheap] if cheap else []
    if not rec.rows and fresh and main["id"] != "first":
        more.append(first)
    if learn and main["id"] == "first":
        more.append(learn)
    if (x := ways_run.learn(rec)) and not str(main["id"]).startswith("learn:"):
        more.append(_learn(rec, x["scope"], f"a guided lesson. You missed {x['missed']} of {x['tried']} {'here' if x['where'] == x['name'] else 'in ' + x['where']} lately"))
    if card["status"] == "outline" and main["id"] != "first":                  # both ways to use an outline, whichever leads
        more.append(write if main is not write else bring | {"title": "Log your latest work" if logged else "Log practice from anywhere", "meta": "a book, a site, a class"})
    if own and own.week == 0 and rec.rows:
        more.append({"id": "full", "kind": "source", "title": "Take your full test", "meta": "due this week, a few hours in one sitting", "button": "Open", "done": own.taken, "to": "/practice"})
    if redo and main["id"] != "redo" and not (main["kind"] == "redo" and main["start"]["n"] == due):       # not the same misses twice
        more.append(redo)
    if _words(rec):
        w = con.execute("SELECT sum(stage > 0 AND due_at <= ?), sum(stage = 0) FROM words WHERE exam_id = ? AND hidden_at IS NULL", (sets.iso_utc(rec.now), rec.pack.id)).fetchone()
        n, did = min(WORDS, (w[0] or 0) + (w[1] or 0)), con.execute("SELECT count(DISTINCT word_id) FROM word_reviews WHERE at >= ?", (day,)).fetchone()[0]
        if n or did:
            old = min(n, w[0] or 0)
            more.append({"id": "words", "kind": "words", "title": f"{n or did} {_unit(rec)}", "meta": f"{old} due, {n - old} new", "button": "Review", "done": False, "to": "/words"}
                        | ({"title": f"{did} {_unit(rec)}", "meta": "done for today", "done": True} if did >= WORDS or not n else {}))
    last = con.execute("SELECT x.section, x.started_at FROM sections x JOIN sets s ON s.id = x.set_id WHERE s.exam_id = ? AND x.state = 'done' AND x.started_at IS NOT NULL ORDER BY x.started_at DESC LIMIT 1", (rec.pack.id,)).fetchone()
    if len(rec.rows) >= 30 and not section and main["kind"] != "section":
        ids = [s["id"] for s in rec.pack.sections if not s.get("optional") and shape.fill(bank, s["id"], s["blocks"][0], "today")[1]]      # only one that would be dealt in full
        if ids:
            sid = ids[(ids.index(last["section"]) + 1) % len(ids)] if last and last["section"] in ids else ids[0]
            b = rec.pack.section_by_id[sid]["blocks"][0]
            more.append({"id": f"section:{sid}", "kind": "section", "title": f"Timed {b['name']}", "meta": f"{b['questions']} questions, {b['minutes']} min", "button": "Start", "done": bool(last and last["started_at"] >= day and last["section"] == sid), "section": {"section": sid}})
    if rec.profile.get("stage") in ("site", "again") and not logged and main is not bring:
        more.append(bring)
    elif official and main is not official and (named and not _taken(rec, named) or not con.execute("SELECT 1 FROM tests WHERE exam_id = ?", (rec.pack.id,)).fetchone()):
        more.append(official)
    days = study.by_day(rec, 7)
    dates = [(rec.today - timedelta(days=6 - k)).isoformat() for k in range(7)]
    return {"date": rec.today.isoformat(), "days_left": rec.days_left, "main": main, "why": "Your test day has passed. Set the next one in Settings." if (rec.days_left or 0) < 0 else why,
            "more": sorted(more, key=lambda m: m["done"])[:4],
            "week": {"answered": sum(v[0] for v in days.values()), "right": sum(v[1] for v in days.values()), "days": [{"date": d, "answered": days[d][0] if d in days else 0} for d in dates]}}
