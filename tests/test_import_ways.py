"""Every way results come in, on made-up exports and pages: right topics, nothing twice, no question text, and undo."""
import io
import json
import random
import zipfile
from datetime import datetime, timedelta, timezone

from smudge import importer, incoming, prep_sites, sets
from smudge.api.http import ApiError
from tests.test_core_api import Http

TYPES = ["Weaken", "Flaw", "Strengthen", "Necessary Assumption", "Paradox"]


def report(rows, colour=True):
    """A made-up PDF in the shape LawHub's report is said to have: a coloured strip under the picked letter."""
    page = ["BT /F 9 Tf 40 760 Td (Scaled Score: 161) Tj ET", "BT /F 9 Tf 40 740 Td (Section 1) Tj ET", "BT /F 9 Tf 40 725 Td (# Response Subtype Difficulty Total Question Time) Tj ET"]
    for k, (n, given, kind, level, time, ok) in enumerate(rows):
        y = 705 - 16 * k
        if colour:
            page.append(f"{'0.1 0.65 0.6' if ok else '0.95 0.55 0.2'} rg 90 {y - 4} 60 13 re f 0 g")
        page += [f"BT /F 9 Tf {x} {y} Td ({t}) Tj ET" for x, t in ((45, n), (115, given), (180, kind), (360, f"Level {level}"), (450, time))]
    body = "\n".join(page).encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>",
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(body), body)]
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    x = len(out)
    return out + b"xref\n0 5\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer << /Size 5 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % x


def workbook(rows):
    ref = lambda i, j: f"{chr(65 + j)}{i + 1}"  # noqa: E731
    cell = lambda i, j, v: f'<c r="{ref(i, j)}" s="{v[1]}"><v>{v[0]}</v></c>' if isinstance(v, tuple) else f'<c r="{ref(i, j)}" t="inlineStr"><is><t>{v}</t></is></c>'  # noqa: E731
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", f"<workbook {ns}/>")
        z.writestr("xl/styles.xml", f'<styleSheet {ns}><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="45"/></cellXfs></styleSheet>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>" + "".join(f"<row>{''.join(cell(i, j, v) for j, v in enumerate(r) if v != '')}</row>" for i, r in enumerate(rows)) + "</sheetData></worksheet>")
    return b.getvalue()


class Base(Http):
    exam, bank = "lsat", 0

    def setUp(self):
        super().setUp()
        self.call("POST", "/api/onboarding", {"exam": self.exam, "stage": "site", "test_date": None, "timezone": "America/New_York"})

    def raw(self, path, data, name="x", site=None, want=200, **more):
        import http.client
        from urllib.parse import quote
        con = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=20)
        con.request("POST", path, data, {"X-Filename": quote(name)} | ({"X-Site": quote(site)} if site else {}) | more)
        r = con.getresponse()
        got = json.loads(r.read())
        self.assertEqual(r.status, want, got)
        return got

    def save(self, d, **m):
        return self.call("POST", f"/api/imports/{d['id']}/save", {"mapping": d["mapping"] | m})

    def answers(self):
        with self.store.connect() as con:
            return [dict(r) for r in con.execute("SELECT a.*, q.type, q.source_json FROM answers a JOIN questions q ON q.id = a.question_id ORDER BY a.rowid")]


class Files(Base):
    def test_lawhub_report(self):
        rows = [(i + 1, "ABCDE"[i % 5], TYPES[i % 5], i % 5 + 1, "1m 24s" if i % 2 else "48s", i % 3 > 0) for i in range(20)]
        d = self.raw("/api/imports/file", report(rows), "PrepTest 140 9_7_2026.pdf")["draft"]
        self.assertEqual((d["rows"], d["ready"], d["missed"], d["source"]), (20, 20, 7, "LSAC LawHub"))
        self.save(d)
        got = self.answers()
        self.assertEqual([a["correct"] for a in got], [int(r[5]) for r in rows])
        self.assertEqual([a["seconds"] for a in got[:2]], [48, 84])
        self.assertTrue(got[0]["type"].startswith("lr.") and got[0]["answered_at"].startswith("2026-09-07"))
        self.assertEqual(json.loads(got[0]["source_json"])["test"], "PrepTest 140")
        self.assertEqual(self.raw("/api/imports/file", report(rows), "pt140 2026-09-07 (1).pdf")["draft"]["ready"], 0)

    def test_a_report_without_colour_never_guesses(self):
        rows = [(i + 1, "A", "Flaw", 3, "48s", True) for i in range(10)]
        d = self.raw("/api/imports/file", report(rows, colour=False), "PrepTest 140 9_7_2026.pdf")["draft"]
        self.assertEqual((d["ready"], d["unclear_rows"]), (0, 10))

    def test_excel(self):
        day = (datetime(2026, 11, 3) - datetime(1899, 12, 30)).days
        rows = [["My error log"], ["Date", "Topic", "Result", "Time", "Question text"]] + [[(day + i, 1), TYPES[i % 5], "Wrong" if i % 2 else "Right", (95 / 86400, 2), "Which one of the following, if true, most weakens"] for i in range(6)]
        d = self.raw("/api/imports/file", workbook(rows), "log.xlsx", "GMAT Club")["draft"]
        self.assertEqual((d["ready"], d["missed"], d["source"], d["dates"]["from"]), (6, 3, "GMAT Club", "2026-11-03"))
        self.assertNotIn("Question text", d["columns"])
        self.save(d)
        self.assertEqual({a["seconds"] for a in self.answers()}, {95})

    def test_others(self):
        j = [{"questionType": t, "isCorrect": i % 2 == 0, "completedAt": f"2026-12-0{i + 1}T10:00:00Z", "stem": "word " * 60} for i, t in enumerate(TYPES)]
        d = self.raw("/api/imports/file", json.dumps({"data": {"items": j}}).encode(), "me.json")["draft"]
        self.assertEqual((d["ready"], d["missed"]), (5, 2))
        self.assertEqual(self.raw("/api/imports/file", b"\x89PNG\r\n\x1a\n123", "a.png"), {"look": True})
        for bad in (b"", b"\xd0\xcf\x11\xe0abc", b"PK\x03\x04nothing", b"\0\1\2\3" * 50):
            self.assertTrue(self.raw("/api/imports/file", bad, "x", want=400)["error"]["fix"])

    def test_no_question_text_is_kept(self):
        text = "If all swans are white, which one of the following must also be true about birds?"
        rows = [{"Question": f"{text} {i}", "Topic": "Flaw", "Result": "wrong", "Date": "2026-12-01", "Notes": "I mixed up sufficient and necessary " * 4, "Your answer": text} for i in range(4)]
        with sets.opened(self.store) as rec:
            d = importer.draft_rows(rec, "x", list(rows[0]), rows)
            importer.commit(rec, d["id"], None, keep=False)
        with self.store.connect() as con:
            kept = con.execute("SELECT rows_json FROM imports WHERE id = ?", (d["id"],)).fetchone()[0]
        self.assertNotIn("swans", kept)
        self.assertGreater(d["left_behind"], 0)
        self.save(d)
        with self.store.connect() as con:
            self.assertNotIn("swans", "\n".join(con.iterdump()))
            self.assertEqual(con.execute("SELECT count(*) FROM reviews WHERE note LIKE 'I mixed up%'").fetchone()[0], 4)      # their own words are theirs
        self.assertEqual(len({a["question_id"] for a in self.answers()}), 4)


class Twice(Base):
    ROWS = [{"No.": str(i + 1), "Section": "1", "Topic": TYPES[i % 5], "Result": "wrong" if i % 4 == 0 else "right"} for i in range(20)]

    def bring(self, rows=None, set_="PT 140", at="2026-12-01", source="7Sage", **m):
        rows = rows or self.ROWS
        with sets.opened(self.store) as rec:
            d = importer.draft_rows(rec, "Pasted", list(rows[0]), rows, source)
        d = self.call("POST", f"/api/imports/{d['id']}/check", {"mapping": d["mapping"] | {"fixed": {"at": at, "set": set_}} | m})
        return self.save(d)["added"]

    def test_a_page_with_no_dates(self):
        self.assertEqual(self.bring(), 20)
        self.assertEqual(self.bring(), 0)
        self.assertEqual(self.bring(at="2026-12-09"), 0)                 # another day typed in: still the same answers
        self.assertEqual(self.bring(set_="PrepTest 140", source="LSAC LawHub"), 0)
        self.assertEqual(self.bring(set_="PT 141"), 20)
        self.assertEqual(self.bring(at="2026-12-20", again=True), 20)    # they say it is a second go

    def test_an_export_after_a_paste(self):
        self.bring()
        dated = lambda day: [r | {"Date": day, "Test": "PT 140"} for r in self.ROWS]  # noqa: E731
        self.assertEqual(self.bring(dated("2026-11-28"), None, None), 0)     # the export knows the real day
        self.assertEqual(self.bring(dated("2026-12-15"), None, None), 20)    # later than the paste: they sat it again
        self.assertEqual(self.bring(dated("2026-12-15"), None, None), 0)

    def test_question_12_of_two_quizzes(self):
        self.assertEqual(self.bring(set_="Quiz 1"), 20)
        self.assertEqual(self.bring(set_="Quiz 2"), 20)
        self.assertEqual(len({a["question_id"] for a in self.answers()}), 40)

    def test_newer_export_adds_only_what_is_new(self):
        rnd, start = random.Random(4), datetime(2026, 10, 1, 9, tzinfo=timezone.utc)
        rows = [{"question id": f"{90000 + i}", "topic": rnd.choice(TYPES), "result": rnd.choice(["right", "wrong"]), "date": (start + timedelta(hours=5 * i)).isoformat()} for i in range(300)]
        self.assertEqual(self.bring(rows[:200], None, None), 200)
        self.assertEqual(self.bring(rows, None, None), 100)
        self.assertEqual(self.bring(rows[::-1], None, None), 0)
        for i in self.call("GET", "/api/imports")["imports"]:
            self.call("DELETE", f"/api/imports/{i['id']}")
        with self.store.connect() as con:
            left = [con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("answers", "exposures", "reviews")]
            self.assertEqual(left + [con.execute("SELECT count(*) FROM questions WHERE origin = 'logged'").fetchone()[0]], [0, 0, 0, 0])

    def test_blank_and_disagreeing_rows_do_not_count(self):
        rows = [self.ROWS[0] | {"Result": "Omitted", "Your answer": "", "Correct answer": "B"}, self.ROWS[1] | {"Result": "right", "Your answer": "A", "Correct answer": "B"},
                self.ROWS[2] | {"Result": "right", "Your answer": "C", "Correct answer": "C"}]
        self.assertEqual(self.bring(rows), 1)

    def test_running_totals(self):
        put = lambda rows, **m: self.call("POST", "/api/log/totals", {"site": "UWorld", "rows": [{"scope": s, "right": r, "n": n} for s, r, n in rows], "at": "2026-12-01"} | m)  # noqa: E731
        a = put([("lr.weaken", 6, 10), ("lr.flaw", 3, 5)], so_far=True)
        self.assertEqual((a["added"], a["missed"]), (15, 6))
        self.assertEqual(put([("lr.weaken", 6, 10), ("lr.flaw", 3, 5)], so_far=True)["added"], 0)
        b = put([("lr.weaken", 9, 14)], so_far=True)
        self.assertEqual((b["added"], b["missed"]), (4, 1))
        self.assertEqual(put([("lr.weaken", 5, 14)], so_far=True)["lower"][0]["have"], 14)
        self.assertEqual(self.call("GET", "/api/sites")["sites"][0]["answers"] + sum(s["answers"] for s in self.call("GET", "/api/sites")["sites"][1:]), 19)
        self.call("DELETE", f"/api/imports/{b['import_id']}")
        self.assertEqual(len(self.answers()), 15)
        self.call("POST", "/api/log/totals", {"site": "UWorld", "rows": [{"scope": "lr.weaken", "right": 6, "n": 5}]}, want=400)

    def test_typed_results_can_be_taken_out(self):
        out = self.call("POST", "/api/log", {"answers": [{"site": "A book", "scope": "lr.flaw", "correct": True}]})
        self.call("DELETE", f"/api/imports/{out['import_id']}")
        self.assertEqual(self.answers(), [])


class Reviewed(Base):
    """What a fresh reviewer broke."""
    HEAD = "Date,Topic,Result\n"

    def file(self, text, source="7Sage", save=True):
        d = self.call("POST", "/api/imports", {"name": "x.csv", "text": text, "source": source})
        return self.save(d) if save else d

    def test_the_key_is_not_the_result(self):
        self.file("Date,Type,Your Answer,Correct Answer,Result\n" + "".join(f"2026-12-0{i + 1},Flaw,A,{k},Incorrect\n" for i, k in enumerate("CBCDC")))
        self.assertEqual([a["correct"] for a in self.answers()], [0] * 5)

    def test_a_column_called_incorrect(self):
        d = self.file("Date,Type,Incorrect\n2026-12-01,Flaw,Yes\n2026-12-02,Flaw,No\n", save=False)
        self.save(d, result={"column": "Incorrect", "flip": False})
        self.assertEqual([a["correct"] for a in self.answers()], [0, 1])

    def test_letters_as_results(self):
        self.assertEqual(self.file("Date,Type,Result\n2026-12-01,Flaw,C\n2026-12-02,Flaw,I\n")["missed"], 1)
        self.assertEqual(self.file("Date,Type,Result\n2026-12-03,Flaw,C\n2026-12-04,Flaw,B\n", save=False)["ready"], 0)

    def test_a_file_after_running_totals(self):
        self.call("POST", "/api/log/totals", {"site": "7Sage", "so_far": True, "at": "2026-12-10", "rows": [{"scope": "lr.flaw", "right": 20, "n": 30}]})
        rows = self.HEAD + "".join(f"2026-11-{i % 28 + 1:02},Flaw,{'Right' if i < 20 else 'Wrong'}\n" for i in range(30))
        self.assertEqual(self.file(rows, save=False)["ready"], 0)
        self.assertEqual(self.file(rows + "2026-12-15,Flaw,Right\n")["added"], 1)

    def test_seconds_left_out(self):
        self.file(self.HEAD + "".join(f"2026-12-01 10:0{i}:33,Flaw,Right\n" for i in range(9)))
        self.assertEqual(self.save(self.file(self.HEAD + "".join(f"12/1/2026 10:0{i} AM,Flaw,Right\n" for i in range(9)), save=False), dates_sure=True)["added"], 0)

    def test_two_sites_on_one_day(self):
        rows = self.HEAD + "2026-12-01,Flaw,Right\n" * 10
        self.assertEqual([self.file(rows)["added"], self.file(rows, "GMAT Club")["added"], self.file(rows)["added"]], [10, 10, 0])

    def test_one_module_then_both(self):
        one = "\n".join(f"{i + 1}.\nFlaw\nCorrect" for i in range(10))
        added = []
        for text in (one, one + "\n" + one):
            d = self.call("POST", "/api/imports/paste", {"text": text, "source": "7Sage"})["draft"]
            added.append(self.save(d, fixed={"at": "2026-12-01", "set": "Drill 9"})["added"])
        self.assertEqual(added, [10, 10])

    def test_a_topic_comes_before_a_sub_topic_of_another(self):
        """Every name and common word for a topic still means that topic, now that topics have parts of their own."""
        with sets.opened(self.store) as rec:
            for w, want in (("Flaw", "lr.flaw"), ("Strengthen", "lr.strengthen"), ("Justify", "lr.sufficient_assumption"), ("Detail", "rc.detail")):
                self.assertEqual(importer.guess_type(rec, w), (want, True), w)
            self.assertEqual(importer.guess_type(rec, "Time shift"), ("lr.flaw.time_shift", True))            # exactly the name of a part: filed there
            self.assertFalse(importer.guess_type(rec, "Shift")[1])                                         # only like one: asked
            subs = [(f"{t['id']}.{u['id']}", u["name"]) for t in rec.pack.types for u in t["subtypes"]]
            twice = {n for _, n in subs if sum(n == m for _, m in subs) > 1}
            self.assertTrue(twice)
            for n in twice:
                self.assertFalse(importer.guess_type(rec, n)[1], n)
        rows = lambda topic: self.HEAD + f"2026-12-01,{topic},Wrong\n"  # noqa: E731
        self.assertEqual([self.file(rows("Flaw"))["added"], self.file(rows("Time shift"), save=False)["ready"]], [1, 0])      # the same answer, said more closely

    def test_a_pick_stays_in_its_section(self):
        d = self.file("Date,Section,Topic,Result\n2026-12-01,LR,Main Point,Right\n2026-12-01,RC,Main Point,Wrong\n", save=False)
        self.save(d, values=d["mapping"]["values"] | {"type": {"Main Point": "lr.main_conclusion"}})
        self.assertEqual([a["type"] for a in self.answers()], ["lr.main_conclusion", "rc.main_point"])

    def test_short_question_text(self):
        self.file("Date,Topic,Result,Your answer,Answer key,Title\n" + "2026-12-01,Flaw,Wrong,The quimber is white,The quimber is black,What is the zorble of x here?\n" * 2)
        with self.store.connect() as con:
            self.assertNotRegex("\n".join(con.iterdump()), "quimber|zorble")

    def test_awkward_files_get_an_answer(self):
        self.assertEqual(self.file(self.HEAD + "9999-12-31 23:59:59,Flaw,Right\n", save=False)["ready"], 0)
        self.raw("/api/imports/file", b"[" * 200_000, "a.json", want=400)
        self.raw("/api/imports/file", b"a,b\n1," + b"x" * 200_000 + b"\n", "a.csv", want=400)
        self.assertIsNone(prep_sites.by_url("https://["))

    def test_a_big_day_is_quick(self):
        import time
        rows = self.HEAD + "".join(f"2026-12-01,{TYPES[i % 5]},{'Right' if i % 3 else 'Wrong'}\n" for i in range(5000))
        self.file(rows)
        t = time.monotonic()
        self.assertEqual(self.file(rows, save=False)["ready"], 0)
        self.assertLess(time.monotonic() - t, 5)


class Paste(Base):
    def paste(self, text="", want=200, **more):
        return self.call("POST", "/api/imports/paste", {"text": text} | more, want=want)

    def test_a_site_whose_terms_say_no(self):
        self.assertIn("Type", self.paste("x", want=409, source="UWorld")["error"]["fix"])
        self.raw("/api/imports/look", b"\x89PNG\r\n\x1a\n", "a.png", "UWorld", want=409)
        self.raw("/api/imports/look", b"\x89PNG\r\n\x1a\n", "a.png", "LSAT Lab", want=409)

    def test_loose_lines(self):
        d = self.paste("PrepTest 140 Results\n" + "\n".join(f"{i + 1}.\n{TYPES[i % 5]}\n{'Correct' if i % 3 else 'Incorrect'}\n1:0{i % 10}\nHard" for i in range(12)))["draft"]
        self.assertEqual((d["ready"], d["missed"]), (12, 4))
        self.assertTrue(d["undated"])

    def test_totals(self):
        got = self.paste("By type\nWeaken 12/20 60%\nFlaw\t9 of 11\nMystery 1/2")["totals"]
        self.assertEqual([(g["scope"], g["right"], g["n"]) for g in got], [("lr.weaken", 12, 20), ("lr.flaw", 9, 11), (None, 1, 2)])

    def test_whole_questions_are_turned_away(self):
        words = " ".join(f"word{i}" for i in range(9))
        self.paste("\n".join(f"{i + 1}. {words}\nCorrect\n" + "\n".join(f"{c}) {words}" for c in "ABCDE") + f"\n{words}\n{words}" for i in range(5)), want=400)

    def test_the_better_reading_wins(self):
        t = {"columns": ["#", "Type", "Result"], "rows": [{"#": str(i + 1), "Type": TYPES[i % 5], "Result": "Correct"} for i in range(6)]}
        d = self.paste("junk", tables=[{"columns": ["Menu", "Column 2"], "rows": [{"Menu": "Home", "Column 2": "x"}] * 4}, t])["draft"]
        self.assertEqual(d["ready"], 6)
        self.assertEqual(len(self.call("GET", "/api/imports")["imports"]), 1)

    def test_reply_from_an_ai(self):
        kind, (cols, rows) = incoming.from_reply('Here: ```json\n[{"number": 1, "result": "wrong", "topic": "Flaw", "stem": "secret"}, {"number": 2, "result": "unsure", "topic": "Flaw"}]```')
        self.assertEqual((kind, cols, rows[1]["Result"]), ("rows", ["Question number", "Result", "Topic"], ""))
        self.assertEqual(incoming.from_reply('[{"topic": "Flaw", "right": 3, "total": 4}]')[0], "totals")
        self.assertRaises(ApiError, incoming.from_reply, "I could not read it.")


class CollegeBoard(Base):
    exam = "sat"

    def test_score_details(self):
        rows = []
        for sec, dom, n in (("Reading and Writing", "Craft and Structure", 27), ("Reading and Writing", "Information and Ideas", 27), ("Math", "Algebra", 22), ("Math", "Advanced Math", 22)):
            rows += [f"{i + 1}\t{sec}\t\t\n{'Incorrect' if i % 5 == 0 else 'Correct'}\n\n{dom}" for i in range(n)]
        full = "Question\tSection\tYour Answer\tDomain\n" + "\n".join(rows)
        d = self.call("POST", "/api/imports/paste", {"text": full, "source": "College Board (Bluebook)"})["draft"]
        self.assertEqual((d["rows"], d["ready"]), (98, 98), d["words"])
        self.assertEqual(self.save(d, fixed={"at": "2026-12-05", "set": "Practice Test 4"})["added"], 98)
        self.assertEqual({(w["value"], w["to"]) for w in d["words"] if w["field"] == "type"} & {("Algebra", "math.algebra")}, {("Algebra", "math.algebra")})
        math = self.call("POST", "/api/imports/paste", {"text": "\n".join(rows[54:]), "source": "College Board (Bluebook)"})["draft"]
        self.assertEqual(self.save(math, fixed={"at": "2026-12-09", "set": "Practice Test 4"})["added"], 0)


class Extension(Base):
    T = [{"columns": ["#", "Type", "Result"], "rows": [{"#": str(i + 1), "Type": "Flaw", "Result": "Correct"} for i in range(6)]}]

    def send(self, want=200, key=None, origin="chrome-extension://abcdefghijklmnop", url="https://7sage.com/analytics", path="/api/ext/results"):
        key = key if key is not None else self.call("POST", "/api/sites/key", {})["key"]
        return self.raw(path, json.dumps({"url": url, "tables": self.T}).encode(), want=want, **{"Origin": origin, "X-Import-Key": key, "Sec-Fetch-Site": "cross-site"})

    def test_it_makes_a_draft_and_nothing_more(self):
        out = self.send()
        self.assertEqual(list(out), ["id"])
        self.assertEqual(self.answers(), [])
        self.assertEqual(self.call("GET", f"/api/imports/{out['id']}")["source"], "7Sage")

    def test_who_is_turned_away(self):
        self.send(401, key="wrong")
        self.send(401, key="")
        self.send(403, origin="https://7sage.com")
        self.send(403, origin="https://evil.example")
        self.send(403, url="https://uworld.com/x")
        self.send(403, url="https://7sage.com.evil.example/x")
        self.send(403, url="https://app.lawhub.org/x")
        for path in ("/api/imports/paste", "/api/log", "/api/ext/../log"):      # an extension reaches its own addresses only
            self.assertIn("error", self.send(404 if ".." in path else 403, path=path))


    def test_another_extension_cannot_read_the_record(self):
        """What Chrome sends for an extension that may reach this computer: no Origin, and "none"."""
        import http.client
        def get(path, **h):
            con = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=20)
            con.request("GET", path, headers={k.replace("_", "-"): v for k, v in h.items()})
            return con.getresponse().status
        for path in ("/api/state", "/api/export", "/api/sites"):
            self.assertEqual(get(path, Sec_Fetch_Site="none", Sec_Fetch_Mode="cors"), 403)
            self.assertEqual(get(path, Sec_Fetch_Site="none", Sec_Fetch_Mode="no-cors"), 403)
            self.assertEqual(get(path, Sec_Fetch_Site="same-origin", Sec_Fetch_Mode="cors"), 200)
            self.assertEqual(get(path, Sec_Fetch_Site="none", Sec_Fetch_Mode="navigate"), 200)
        self.assertEqual(get("/api/ext/hello", Sec_Fetch_Site="none", Sec_Fetch_Mode="cors"), 401)


class Sites(Base):
    def test_the_list_keeps_its_own_rules(self):
        for s in prep_sites.load()["sites"]:
            with self.subTest(s["id"]):
                self.assertTrue(s["ways"] and set(s["ways"]) <= set(prep_sites.WAYS) and s["steps"] and s["comes"] and "type" in s["ways"])
                if "extension" in s["ways"]:
                    free = all(t["read"] and t["automated"] == "silent" and t["own_extension"] == "not addressed" for t in s["terms"])
                    self.assertTrue(free or "could close your account. Your call." in s["why"], s["name"])      # where the terms say no, the student is told first
        import re
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "connectors" / "browser"
        may = {s["url"].split("//")[1].removeprefix("www.") for s in prep_sites.load()["sites"] if "extension" in s["ways"]}
        man = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual({re.sub(r"^https://(\*\.)?|/\*$", "", h) for h in man["optional_host_permissions"]}, may)
        self.assertEqual(set(man["host_permissions"]), {"http://127.0.0.1/*", "http://localhost/*"})
        self.assertLessEqual(set(man["permissions"]), {"storage", "scripting"})


del Http      # not a test itself
