"""What each publisher gives away. `files` makes a source one-click; without it, it is a link and the student logs the result.

Checked on 22 December 2026. LSAC, ETS and ACT post these files with no sign-in and allow personal, non-commercial use. College Board
and GMAC do not allow copying their questions into another tool, so theirs are links only. Keep it that way.
"""
from __future__ import annotations

from typing import Any, Callable

from smudge.official import act, gre, lsac
from smudge.official.common import Parsed

LSAC = {"publisher": "LSAC", "terms_url": "https://www.lsac.org/about/lsac-policies/terms-conditions-use", "hosts": ("www.lsac.org", "lsac.org")}
ETS = {"publisher": "ETS", "terms_url": "https://www.ets.org/legal/permissions/licensing.html", "hosts": ("www.ets.org", "ets.org")}
ACT = {"publisher": "ACT", "terms_url": "https://www.act.org/content/act/en/terms-of-use.html", "hosts": ("www.act.org", "act.org")}
KHAN = {"publisher": "Khan Academy", "terms_url": "https://www.khanacademy.org/about/tos"}
CB = {"publisher": "College Board", "terms_url": "https://privacy.collegeboard.org/student-legal-terms"}
GMAC = {"publisher": "GMAC", "terms_url": "https://www.gmac.com/about-us/gmac-legal-information/trademarks-and-copyrights/copyrights"}
_LSAC = "https://www.lsac.org/sites/default/files/media/"
_ETS = "https://www.ets.org/content/dam/ets-org/pdfs/gre/gre-screen-reader-practice-test-"
_ACT = "https://www.act.org/content/dam/act/"


def _lsat(id: str, name: str, file: str, what: str, when: str) -> dict[str, Any]:
    return LSAC | {"id": f"lsat-lsac-{id}", "exam": "lsat", "name": name, "what": what, "when": when, "url": _LSAC + file, "files": {"booklet": _LSAC + file}, "parse": lsac.parse}


def _gre(n: int, when: str) -> dict[str, Any]:
    return ETS | {"id": f"gre-ets-pt{n}", "exam": "gre", "name": f"Practice Test {n}", "what": "70 questions with keys. No score table.", "when": when,
                  "url": "https://www.ets.org/gre/test-takers/general-test/prepare.html", "files": {k: f"{_ETS}{n}-{f}.docx" for k, f in (("quant", "quant"), ("verbal", "verbal"), ("key", "answer-key"))},
                  "parse": gre.parse}


def _act(n: int, file: str, when: str) -> dict[str, Any]:
    return ACT | {"id": f"act-pt{n}", "exam": "act", "name": f"Practice Test {n}", "what": "171 questions with keys and a score table.", "when": when, "url": _ACT + file,
                  "files": {"booklet": _ACT + file}, "parse": act.parse}


def _link(who: dict[str, Any], id: str, exam: str, name: str, what: str, url: str, when: str | None = None, log: list[str] | None = None) -> dict[str, Any]:
    return who | {"id": id, "exam": exam, "name": name, "what": what, "url": url, "when": when, "log": log or []}


SOURCES: list[dict[str, Any]] = [
    _lsat("2025-09", "September 2025 test", "Disclosure%202026_accessible.pdf", "78 questions with keys and a score table.", "A whole test in the last two weeks."),
    _lsat("2025-04", "April 2025 test", "Disclosure%202025_accessible.pdf", "77 questions with keys and a score table.", "A whole test, about a month out."),
    _lsat("2024-02", "February 2024 test", "Disclosure-2024.pdf", "52 questions with keys. Its logic games are left out.", "Timed sections, any time."),
    _lsat("2023-01", "January 2023 test", "January-2023-LSAT-Disclosure-Booklet.pdf", "53 questions with keys. Its logic games are left out.", "Timed sections, any time."),
    _lsat("2022-04", "April 2022 test", "April-2022-LSAT-Disclosure-Booklet.pdf", "52 questions with keys. Its logic games are left out.", "Timed sections, after LawHub PrepTest 157. Listed topics show the same 52 questions in half of that test."),
    _link(LSAC, "lsat-lawhub", "lsat", "LawHub practice tests", "4 full tests on the real test screen. Free account.", "https://www.lawhub.org/prepare-for-the-lsat/prepare-with-lawhub/official-lsat-practice-tests",
          "One in week 1, then about one a month. Keep one for the last month.", ["LawHub PrepTest"]),
    _gre(1, "Section by section, from week 4."),
    _gre(3, "Section by section, from week 4."),
    _link(ETS, "gre-powerprep", "gre", "POWERPREP", "2 full tests that adapt like the real one. Free ETS account.", "https://www.ets.org/gre/test-takers/general-test/prepare/powerprep.html",
          "Test 1 in week 1. Keep Test 2 until two weeks out.", ["POWERPREP Test 1", "POWERPREP Test 2"]),
    _link(ETS, "gre-paper-book", "gre", "Paper practice book", "70 questions with keys, percent correct and a score table.", "https://www.ets.org/content/dam/ets-org/pdfs/gre/paper-delivered-test-practice-book.pdf",
          None, ["Paper practice book"]),
    _link(KHAN, "gre-khan", "gre", "Maths lessons", "Videos ETS recommends, topic by topic.", "https://www.ets.org/gre/test-takers/general-test/prepare/khan-prep-videos.html", "When you got a topic wrong and want it taught."),
    _link(ETS, "gre-math-review", "gre", "Math Review", "100 pages: every topic on the test, with exercises and answers.", "https://www.ets.org/pdfs/gre/gre-math-review.pdf", "One topic a day in the first month."),
    _act(1, "unsecured/documents/Preparing-for-the-ACT.pdf", "Sit it whole in week 1."),
    _act(2, "unsecured/documents/ACT-Test-Prep-ACT-Practice-Test-2-Form.pdf", "Timed sections, any time."),
    _act(3, "secured/documents/ACT-Test-Prep-ACT-Practice-Test-3-Form.pdf", "Timed sections, any time."),
    _act(4, "secured/documents/ACT-Test-Prep-ACT-Practice-Test-4-Form.pdf", "Sit it whole, a month out."),
    _act(5, "secured/documents/ACT-Test-Prep-ACT-Practice-Test-5-Form.pdf", "Save it for the last two weeks."),
    _link(CB, "sat-bluebook", "sat", "Bluebook practice tests", "Full tests that adapt, on the real test screen. Free account.", "https://bluebook.collegeboard.org/students/download-bluebook",
          "One in week 1, the rest in the last month.", [f"Bluebook Practice Test {n}" for n in range(4, 12)]),
    _link(CB, "sat-paper", "sat", "Paper practice tests", "8 tests, 120 questions each, with full explanations.", "https://satsuite.collegeboard.org/practice/practice-tests/paper",
          "Longer than the real test. Good for sections.", [f"Paper Practice Test {n}" for n in range(4, 12)]),
    _link(KHAN, "sat-khan", "sat", "Digital SAT course", "Free lessons, videos and practice for every skill, made with College Board.", "https://www.khanacademy.org/digital-sat", "When you got a skill wrong and want it taught."),
    _link(CB, "sat-question-bank", "sat", "Question bank", "Thousands of questions by skill and difficulty, with explanations. No account.", "https://satsuitequestionbank.collegeboard.org", "When one skill keeps costing you points."),
    _link(GMAC, "gmat-starter-kit", "gmat", "Official Starter Kit", "2 full practice exams and about 70 questions. Free account.", "https://www.mba.com/exam-prep/gmat-official-starter-kit",
          "Exam 1 in week 1. Exam 2 two weeks out.", ["Official Practice Exam 1", "Official Practice Exam 2"]),
]
# Which free test the plan names, and when: 0 is this week, -2 is two weeks before the test. The `when` lines above say the same.
WEEKS: dict[str, list[tuple[int, str]]] = {
    "gre": [(0, "POWERPREP Test 1"), (-2, "POWERPREP Test 2")],
    # Six free whole tests, spread out: a default, not a rule. Blueprint and 7Sage say one every week or two near the end, LSAT Demon says at most one a month.
    "lsat": [(0, "LawHub PrepTest"), (-12, "LawHub PrepTest"), (-8, "LawHub PrepTest"), (-4, "April 2025 test"), (-2, "LawHub PrepTest"), (-1, "September 2025 test")],
    "act": [(0, "Practice Test 1"), (-4, "Practice Test 4"), (-2, "Practice Test 5")],
    "sat": [(0, "Bluebook Practice Test 4"), (-3, "Bluebook Practice Test 5"), (-1, "Bluebook Practice Test 6")],
    "gmat": [(0, "Official Practice Exam 1"), (-2, "Official Practice Exam 2")],
}
BY_ID = {s["id"]: s for s in SOURCES}
SITES = [{"name": "Any prep site", "url": "", "note": "Log results as you go, or bring a file."}]


def parse(source: dict[str, Any], files: dict[str, bytes]) -> Parsed:
    run: Callable[..., Parsed] = source["parse"]
    return run(files, source["id"], source["name"], source["url"])
