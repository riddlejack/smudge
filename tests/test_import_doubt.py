"""The second review: what a mark means depends on its column, and a wrong record is worse than none. Every case goes in by each way it can arrive."""
import contextlib
import csv
import io
import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

from smudge import importer, incoming, sets, verdict
from smudge.api.http import ApiError
from tests import test_import_ways as ways

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def book(tabs, hidden=()):
    """An .xlsx with these tabs: {name: rows}. A cell may be (value, style)."""
    cell = lambda v: f'<c s="{v[1]}"><v>{v[0]}</v></c>' if isinstance(v, tuple) else f'<c t="inlineStr"><is><t>{escape(v)}</t></is></c>'  # noqa: E731
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", f"<workbook {NS}><sheets>" + "".join(f'<sheet name="{n}" sheetId="{k}"{" state=" + chr(34) + "hidden" + chr(34) if n in hidden else ""}/>' for k, n in enumerate(tabs, 1)) + "</sheets></workbook>")
        z.writestr("xl/styles.xml", f'<styleSheet {NS}><cellXfs><xf numFmtId="0"/><xf numFmtId="20"/></cellXfs></styleSheet>')
        for k, rows in enumerate(tabs.values(), 1):
            z.writestr(f"xl/worksheets/sheet{k}.xml", f"<worksheet {NS}><sheetData>" + "".join(f"<row>{''.join(map(cell, r))}</row>" for r in rows) + "</sheetData></worksheet>")
    return b.getvalue()


def text(columns, rows, sep=","):
    out = io.StringIO()
    csv.writer(out, delimiter=sep, lineterminator="\n").writerows([columns] + rows)
    return out.getvalue()


class Doubt(ways.Base):
    ALL = ("csv", "text", "excel", "json", "paste", "copied page", "extension")

    def by(self, way, columns, rows, source="7Sage"):
        """The same table, brought in one way or another. The draft."""
        page = [{"columns": columns, "rows": [dict(zip(columns, r)) for r in rows]}]
        if way == "csv":
            return self.raw("/api/imports/file", text(columns, rows).encode(), "a.csv", source)["draft"]
        if way == "text":
            return self.call("POST", "/api/imports", {"name": "a.csv", "text": text(columns, rows), "source": source})
        if way == "excel":
            return self.raw("/api/imports/file", book({"Log": [columns] + rows}), "a.xlsx", source)["draft"]
        if way == "json":
            return self.raw("/api/imports/file", json.dumps(page[0]["rows"]).encode(), "a.json", source)["draft"]
        if way == "paste":
            return self.call("POST", "/api/imports/paste", {"text": text(columns, rows, "\t"), "source": source})["draft"]
        if way == "copied page":
            return self.call("POST", "/api/imports/paste", {"text": "", "tables": page, "source": source})["draft"]
        key = self.call("POST", "/api/sites/key", {})["key"]
        got = self.raw("/api/ext/results", json.dumps({"url": "https://7sage.com/analytics", "tables": page}).encode(), **{"Origin": "chrome-extension://abc", "X-Import-Key": key, "Sec-Fetch-Site": "cross-site"})
        return self.call("GET", f"/api/imports/{got['id']}")

    def refused(self, d, **m):
        """Saving is turned down and nothing is written."""
        n = len(self.answers())
        got = self.call("POST", f"/api/imports/{d['id']}/save", {"mapping": d["mapping"] | m}, want=409)["error"]
        self.assertEqual((got["code"], len(self.answers())), ("confirm", n))
        return got["message"]

    def saved(self, d, **m):
        done = self.save(d, **m)
        out = [a["correct"] for a in self.answers() if a["import_id"] == done["id"]]
        self.call("DELETE", f"/api/imports/{done['id']}")
        return out

    def every(self, columns, rows, ways_=ALL):
        for way in ways_:
            with self.subTest(way):
                yield self.by(way, columns, rows)

    def log(self, heading, marks, **more):
        return ["Date", "Topic", heading], [[f"2026-12-0{i + 1}", "Flaw", m] for i, m in enumerate(marks)]


class RightOrWrong(Doubt):
    def test_a_heading_about_misses_is_asked_about(self):
        for heading in ("Got it wrong?", "Mistake", "Error?", "Not correct", "I missed this", "Wrong", "Incorrect", "Zorbled"):
            c, r = self.log(heading, ["Yes", "Yes", "Yes", "No"])
            for d in self.every(c, r, self.ALL if heading == "Got it wrong?" else ("csv",)):
                if heading == "Zorbled":                        # a word nobody can place is not taken by itself. Picked by hand, it is still asked about
                    self.assertNotIn("correct", d["mapping"]["columns"])
                    d = self.call("POST", f"/api/imports/{d['id']}/check", {"mapping": d["mapping"] | {"columns": d["mapping"]["columns"] | {"correct": heading}}})
                    self.assertEqual((d["ready"], d["asks"][0]["missed"]), (0, 1))
                    self.assertEqual(self.saved(d, result={"column": heading, "flip": True}), [0, 0, 0, 1])
                    continue
                self.assertEqual((d["ready"], d["waiting"], d["asks"][0]["missed"], d["asks"][0]["right"]), (0, 4, 3, 1), heading)
                self.assertEqual(self.refused(d), f"3 missed, 1 right. Is that correct? Under “{heading}”, “Yes” is a miss, “No” is right.")
                self.refused(d, result={"column": "Something else", "flip": False})
                self.assertEqual(self.saved(d, result={"column": heading, "flip": False}), [0, 0, 0, 1])

    def test_turned_round(self):
        c, r = self.log("Got it wrong?", ["Yes", "No", "No"])
        for d in self.every(c, r):
            self.assertEqual(self.saved(d, result={"column": "Got it wrong?", "flip": True}), [1, 0, 0])

    def test_a_tick_beside_each_miss(self):
        for heading in ("Wrong", "Incorrect", "Missed"):
            for mark in ("✓", "x", "TRUE", "1"):
                c, r = self.log(heading, [mark, mark, "", "", ""])
                for d in self.every(c, r, self.ALL if (heading, mark) == ("Missed", "✓") else ("csv",)):
                    self.assertEqual((d["ready"], d["asks"][0]["missed"], d["asks"][0]["right"], d["asks"][0]["empty"]), (0, 2, 3, 3), (heading, mark))
                    self.refused(d)
                    self.assertEqual(self.saved(d, result={"column": heading, "flip": False}), [0, 0, 1, 1, 1])
                    self.assertEqual(len(self.by("csv", c, r)["asks"]), 1)
        d = self.by("csv", *self.log("Wrong", ["✓", "", ""]))         # or an empty cell only means it was not done
        self.assertEqual(self.saved(d, values=d["mapping"]["values"] | {"correct": {"": "skip"}}, result={"column": "Wrong", "flip": False}), [0])

    def test_only_ticks_under_correct(self):
        for mark in ("✓", "x", "Yes"):
            d = self.by("csv", *self.log("Correct", [mark, "", mark]))
            self.assertEqual((d["ready"], d["asks"][0]["missed"], d["asks"][0]["right"]), (0, 1, 2))

    def test_beyond_doubt_is_not_asked(self):
        for heading, marks, want in (("Correct", ["Yes", "No"], [1, 0]), ("isCorrect", ["true", "false"], [1, 0]), ("Correct?", ["1", "0"], [1, 0]), ("Result", ["✓", "✗"], [1, 0]), ("Result", ["Correct", "Incorrect"], [1, 0]),
                                     ("Right/Wrong", ["R", "W"], [1, 0]), ("Score", ["1", "0"], [1, 0]), ("Status", ["Missed", "Correct"], [0, 1]), ("Outcome", ["wrong", "right"], [0, 1])):
            for d in self.every(*self.log(heading, marks), self.ALL if heading == "Correct" else ("csv",)):
                self.assertEqual((d["asks"], d["ready"]), ([], 2), heading)
                self.assertEqual(self.saved(d), want, heading)

    def test_marks_a_plain_heading_does_not_settle(self):
        for heading, marks in (("Status", ["✓", "✗"]), ("Result", ["Yes", "No"]), ("Result", ["1", "0"]), ("Result", ["x", "x"]), ("Blind review", ["Correct", "Incorrect"]), ("Wrong", ["Correct", "Incorrect"])):
            d = self.by("csv", *self.log(heading, marks))
            self.assertEqual((d["ready"], [a["kind"] for a in d["asks"]]), (0, ["result"]), heading)

    def test_guessed_before_wrong(self):
        c, r = ["Date", "Topic", "Guessed", "Wrong"], [["2026-12-01", "Flaw", "Yes", "No"], ["2026-12-02", "Flaw", "No", "Yes"], ["2026-12-03", "Flaw", "No", "Yes"]]
        for d in self.every(c, r):
            self.assertEqual((d["mapping"]["columns"]["correct"], d["ready"], d["asks"][0]["missed"]), ("Wrong", 0, 2))
            self.assertEqual(self.saved(d, result={"column": "Wrong", "flip": False}), [1, 0, 0])
        d = self.by("csv", c, r)
        guessed = d["mapping"] | {"columns": d["mapping"]["columns"] | {"correct": "Guessed"}, "result": {"column": "Guessed", "flip": False}}
        self.call("POST", f"/api/imports/{d['id']}/check", {"mapping": guessed})
        self.refused(d | {"mapping": guessed | {"columns": d["mapping"]["columns"]}})                           # what was said about one column does not carry to another
        only = self.by("csv", c[:3], [x[:3] for x in r])
        self.assertEqual(("correct" in only["mapping"]["columns"], only["ready"]), (False, 0))

    def test_a_column_for_right_and_one_for_wrong(self):
        for mark, other in (("x", ""), ("✓", ""), ("1", "0"), ("Yes", "No")):
            c, r = ["Date", "Topic", "Right", "Wrong"], [["2026-12-01", "Flaw", mark, other], ["2026-12-02", "Flaw", other, mark], ["2026-12-03", "Flaw", mark, other], ["2026-12-04", "Flaw", other, other]]
            for d in self.every(c, r, self.ALL if mark == "x" else ("csv",)):
                self.assertEqual((d["ready"], d["missed"], d["left_out"]), (3, 1, [{"why": "No result in this row.", "rows": 1}]), mark)
                self.assertEqual(self.saved(d), [1, 0, 1])
        d = self.by("csv", ["Date", "Topic", "Right", "Wrong"], [["2026-12-01", "Flaw", "x", "x"], ["2026-12-02", "Flaw", "x", ""]])
        self.assertEqual((d["ready"], d["left_out"][0]["why"]), (1, "Marked as right and as wrong."))

    def test_answers_that_show_which_way_round(self):
        c, r = ["Date", "Topic", "Reviewed", "Your answer", "Answer key"], [["2026-12-01", "Flaw", "Yes", "A", "B"], ["2026-12-02", "Flaw", "No", "C", "C"]]
        d = self.by("csv", c, r)
        self.assertEqual(self.saved(d), [0, 1])                 # the two answers are enough. "Reviewed" is left alone
        d = self.by("csv", c, r)
        d = self.call("POST", f"/api/imports/{d['id']}/check", {"mapping": d["mapping"] | {"columns": d["mapping"]["columns"] | {"correct": "Reviewed"}}})
        self.assertEqual((d["asks"][0]["missed"], d["asks"][0]["right"]), (1, 1))
        self.assertEqual(self.saved(d, result={"column": "Reviewed", "flip": False}), [0, 1])

    def test_command_line(self):
        from smudge import cli
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "a.csv"
            f.write_text(text(*self.log("Got it wrong?", ["Yes", "Yes", "No"])), encoding="utf-8")
            say, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(say), contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["--data-dir", str(self.store.data_dir), "import", str(f)]), 1)
            self.assertIn("2 missed, 1 right. Is that correct?", err.getvalue())
            self.assertEqual(self.answers(), [])
            with contextlib.redirect_stdout(say):
                self.assertEqual(cli.main(["--data-dir", str(self.store.data_dir), "import", str(f), "--results", "as-read"]), 0)
        self.assertEqual([a["correct"] for a in self.answers()], [0, 0, 1])


class ByValue(Doubt):
    CASES = [("-5", "5", 0), ("−5", "-5", 1), ("1.5", "15", 0), ("1/2", "12", 0), ("0.75", "3/4", 1), (".75", "0.750", 1), ("1 1/2", "1.5", 1), ("1,200", "1200", 1), ("$4", "4", 1), ("75%", "0.75", 1), ("−3/4", "-0.75", 1), ("12", "12", 1),
             ("50%", "75", 0), ("A", "a", 1), ("A", "C", 0), ("A, C", "C, A", 1), ("B, D", "B", 0), ("0.75", "2/3 or 3/4", 1), ("-1/2", "1/2", 0), ("(B)", "B", 1), ("True", "False", 0)]
    UNSURE = [("75%", "75"), (".333", "1/3"), ("x > 5", "5 < x"), ("2026-03-04", "0.75"), ("1/0", "0"), ("12 cm", "12")]

    def test_same(self):
        for a, b, want in self.CASES:
            self.assertIs(verdict.same(a, b), bool(want), (a, b))
            self.assertIs(verdict.same(b, a) if " or " not in b else bool(want), bool(want), (b, a))
        for a, b in self.UNSURE:
            self.assertIsNone(verdict.same(a, b), (a, b))

    def test_by_each_way(self):
        c = ["Date", "Topic", "Your answer", "Right answer"]
        r = [["2026-12-01", "Flaw", a, b] for a, b, _ in self.CASES] + [["2026-12-01", "Flaw", a, b] for a, b in self.UNSURE] + [["2026-12-01", "Flaw", "Omitted", "B"], ["2026-12-01", "Flaw", "-", "B"], ["2026-12-01", "Flaw", "", "B"]]
        for d in self.every(c, r):
            self.assertEqual({w["why"]: w["rows"] for w in d["left_out"]}, {"The two answers could not be compared.": 6, "Left blank, so not counted.": 2, "No result in this row.": 1})
            self.assertEqual(self.saved(d), [w for *_, w in self.CASES])

    def picture(self, rows):
        with sets.opened(self.store) as rec:
            return importer.draft_rows(rec, "p", *(t := incoming.from_reply(json.dumps(rows))[1]), "7Sage", read_by="Claude", got=t)

    def test_from_a_picture(self):
        d = self.picture([{"number": i + 1, "topic": "Flaw", "given": a, "key": b} for i, (a, b, _) in enumerate(self.CASES)] + [{"number": 90, "topic": "Flaw", "given": "Omitted", "key": "B"}, {"number": 91, "topic": "Flaw", "result": "blank"}, {"number": 92, "topic": "Flaw", "result": "unsure"}])
        self.assertEqual(d["reads"], [str(bool(w)).lower() for *_, w in self.CASES] + ["", "", ""])          # the table on the page shows what will be saved
        self.assertEqual((d["ready"], d["unclear_rows"]), (len(self.CASES), 3))
        self.assertEqual(self.saved(d, fixed={"at": "2026-12-01"}), [w for *_, w in self.CASES])

    def test_a_result_that_says_otherwise(self):
        d = self.by("csv", ["Date", "Topic", "Result", "Your answer", "Right answer"], [["2026-12-01", "Flaw", "Correct", "-5", "5"], ["2026-12-01", "Flaw", "Incorrect", "0.75", "3/4"], ["2026-12-01", "Flaw", "Incorrect", "Omitted", "B"], ["2026-12-01", "Flaw", "Correct", "3", "3"]])
        self.assertEqual((d["ready"], {w["why"]: w["rows"] for w in d["left_out"]}), (1, {"The answers and the result do not agree.": 2, "Left blank, so not counted.": 1}))

    def test_correct_as_the_name_of_the_key(self):
        for n in (3, 4):
            cards = "\n".join(f"Question {i + 1}\nFlaw\nYour answer\n{12 + i}\nCorrect\n{15 + i}" + ("\n1:20" if n == 3 and i == 1 else "") for i in range(n))
            d = self.call("POST", "/api/imports/paste", {"text": cards, "source": "7Sage"})["draft"]
            self.assertEqual((d["ready"], d["asks"][0]["missed"], d["asks"][0]["right"]), (0, n, 0))
            self.refused(d, fixed={"at": "2026-12-01"})
            self.assertEqual(self.saved(d, fixed={"at": "2026-12-01"}, result={"column": "", "flip": False}), [0] * n)
        d = self.by("csv", ["Date", "Topic", "Your answer", "Correct"], [["2026-12-01", "Flaw", "12", "15"], ["2026-12-01", "Flaw", "15", "15"]])
        self.assertEqual(self.saved(d), [0, 1])

    def test_labels_read_off_a_page_as_cells(self):
        pairs = (("12", "15", 0), ("3", "3", 1), ("-5", "5", 0))
        for cells, asks in ((lambda a, b: ["Flaw", "Your answer", a, "Correct", b], 1), (lambda a, b: ["Flaw", f"Your answer {a}", f"Correct {b}"], 1), (lambda a, b: ["Flaw", f"Your answer: {a}", f"Correct answer: {b}"], 0)):
            rows = [cells(a, b) for a, b, _ in pairs]
            for d in self.every([f"Column {k + 1}" for k in range(len(rows[0]))], rows, ("copied page", "extension")):
                self.assertEqual((len(d["asks"]), d["ready"] + d["waiting"]), (asks, 3))
                self.assertEqual(self.saved(d, fixed={"at": "2026-12-01"}, result={"column": "", "flip": False}), [0, 1, 0])
        for shape in ("Question {n}\nFlaw\nYour answer: {a}\nCorrect: {b}", "{n}. Flaw  Your answer: {a}  Correct: {b}"):
            d = self.call("POST", "/api/imports/paste", {"text": "\n".join(shape.format(n=k + 1, a=a, b=b) for k, (a, b, _) in enumerate(pairs)), "source": "7Sage"})["draft"]
            self.assertEqual(self.saved(d, fixed={"at": "2026-12-01"}), [0, 1, 0])
        d = self.by("copied page", ["Column 1", "Column 2", "Column 3"], [[str(k), "Flaw", "Correct"] for k in range(3)])
        self.assertEqual((d["ready"], d["asks"][0]["right"]), (0, 3))           # a word that is the same on every row may be a label

    def test_what_excel_does_to_a_decimal(self):
        d = self.raw("/api/imports/file", book({"A": [["Date", "Topic", "Your answer", "Right answer"], ["2026-12-01", "Flaw", ("0.28999999999999998", 0), "0.29"]]}), "a.xlsx", "7Sage")["draft"]
        self.assertEqual((d["ready"], d["missed"]), (1, 0))

    def test_omitted_by_every_way(self):
        for word in ("Omitted", "Skipped", "—", "Not attempted"):
            for d in self.every(["Date", "Topic", "Result", "Answer key"], [["2026-12-01", "Flaw", word, "B"], ["2026-12-01", "Flaw", "Correct", "B"], ["2026-12-01", "Flaw", "Incorrect", "C"]], self.ALL if word == "Omitted" else ("csv",)):
                self.assertEqual((d["ready"], d["missed"], d["left_out"][0]), (2, 1, {"why": "Left blank, so not counted.", "rows": 1}))
        d = self.call("POST", "/api/imports/paste", {"text": "\n".join(f"{i}\nFlaw\n{w}" for i, w in enumerate(("Correct", "Omitted", "Incorrect", "Omitted"), 1)), "source": "7Sage"})["draft"]
        self.assertEqual((d["ready"], d["missed"]), (2, 1))


class Replace(Doubt):
    LIST = "\n".join(f"{i}\n{'Flaw' if i % 2 else 'Weaken'}\n{'Correct' if i % 3 else 'Incorrect'}" for i in range(1, 7))

    def paste(self, text_=None, want=200, **m):
        d = self.call("POST", "/api/imports/paste", {"text": text_ or self.LIST, "source": "7Sage"})["draft"]
        return d, d["mapping"] | m

    def put(self, d, m, want=200, replace=True):
        return self.call("POST", f"/api/imports/{d['id']}/save", {"mapping": m, "replace": replace}, want=want)

    def setUp(self):
        super().setUp()
        self.first = self.put(*self.paste(fixed={"at": "2026-12-01"}), replace=False)
        self.miss = next(a["id"] for a in self.answers() if not a["correct"])
        with self.store.connect() as con:
            con.execute("INSERT INTO reviews(answer_id, note, cause, created_at) VALUES (?, 'I read it too fast', 'unsure', '2026-12-02')", (self.miss,))
            con.commit()

    def note(self):
        with self.store.connect() as con:
            return con.execute("SELECT note FROM reviews WHERE answer_id = ?", (self.miss,)).fetchone()[0]

    def test_no_day_given_keeps_the_day(self):
        before = self.answers()
        done = self.put(*self.paste())
        self.assertEqual(self.answers(), before)
        self.assertEqual((done["added"], done["replaced"]), (6, {"changed": 6, "added": 0, "kept": 0}))
        self.assertEqual(self.note(), "I read it too fast")

    def test_no_topic_loses_nothing(self):
        before = self.answers()
        d, m = self.paste()
        m["columns"].pop("type")
        self.assertEqual(self.put(d, m)["replaced"]["kept"], 6)
        self.assertEqual((self.answers(), self.note()), (before, "I read it too fast"))

    def test_a_better_reading_changes_what_is_there(self):
        d, m = self.paste()
        m["values"]["type"]["Flaw"] = "lr.principle"
        for _ in range(2):                                      # and again
            self.put(d, m)
            got = self.answers()
            self.assertEqual((len(got), sum(a["type"] == "lr.principle" for a in got), {a["answered_at"][:10] for a in got}, self.note()), (6, 3, {"2026-12-01"}, "I read it too fast"))
            d, _ = self.paste()
        self.assertEqual(len(self.call("GET", "/api/imports")["imports"]), 2)          # the one import, and the draft just made
        self.call("DELETE", f"/api/imports/{self.first['id']}")
        with self.store.connect() as con:
            self.assertEqual([con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("answers", "exposures")], [0, 0])

    def test_a_day_they_type_is_what_they_mean(self):
        self.put(*self.paste(fixed={"at": "2026-12-03"}))
        self.assertEqual({a["answered_at"][:10] for a in self.answers()}, {"2026-12-03"})

    def test_a_dated_file(self):
        c, r = ["Date", "Topic", "Result", "Notes"], [[f"2026-11-0{i + 1}", "Flaw", "Wrong", "from the file" if i else ""] for i in range(4)]
        self.put(d := self.by("csv", c, r), d["mapping"], replace=False)
        with self.store.connect() as con:
            con.execute("UPDATE reviews SET note = 'mine now' WHERE note = 'from the file'")
            con.commit()
        self.put(d := self.by("csv", c, r), d["mapping"])
        with self.store.connect() as con:
            self.assertEqual([x[0] for x in con.execute("SELECT note FROM reviews ORDER BY note")], ["I read it too fast"] + ["mine now"] * 3)
        self.assertEqual(len(self.answers()), 10)


class Vanish(Doubt):
    def left(self, d):
        self.assertEqual(d["rows"], d["ready"] + d["waiting"] + d["already"] + d["unclear_rows"])                  # every row is somewhere
        return {w["why"]: w["rows"] for w in d["left_out"]}

    def paste(self, t):
        return self.call("POST", "/api/imports/paste", {"text": t, "source": "7Sage"})["draft"]

    def test_no_headings(self):
        rows = [[str(i + 1), ways.TYPES[i % 5], "Incorrect" if i % 7 < 3 else "Correct", f"1:{i + 10}"] for i in range(20)]
        for sep in "\t,":
            t = "\n".join(sep.join(r) for r in rows)
            for d in (self.paste(t), self.raw("/api/imports/file", t.encode(), "a.csv", "7Sage")["draft"], self.raw("/api/imports/file", book({"A": rows}), "a.xlsx", "7Sage")["draft"]):
                self.assertEqual((d["rows"], d["ready"], d["missed"], self.left(d)), (20, 20, 9, {}))
        words = [r[1:3] for r in rows]                          # nothing starts with a digit
        d = self.raw("/api/imports/file", "\n".join(",".join(r) for r in words).encode(), "a.csv", "7Sage")["draft"]
        self.assertEqual((d["rows"], d["ready"], d["missed"]), (20, 20, 9))

    def test_a_gap_in_the_numbers(self):
        for shape in ("{}\nFlaw\nIncorrect", "{}. Flaw  Incorrect", "Question {}\nFlaw\nIncorrect", "{}\nFlaw\nIncorrect\n1:0{}"):
            d = self.paste("\n".join(shape.format(i, i) for i in (1, 2, 3, 5, 6, 7)))
            self.assertEqual((d["rows"], d["missed"], self.left(d)), (6, 6, {}), shape)
        uneven = "1\nFlaw\nIncorrect\n2\nFlaw\nIncorrect\n1:20\n5\nFlaw\nIncorrect\n9\nFlaw\nIncorrect\n0:40"
        self.assertEqual(self.paste(uneven)["missed"], 4)
        self.assertEqual(self.paste("\n".join(f"{i}\nFlaw\nIncorrect" for i in range(13, 20)))["missed"], 7)

    def test_more_than_one_tab(self):
        tab = lambda n, res: [["No.", "Topic", "Result"]] + [[str(i + 1), "Flaw", res] for i in range(n)]  # noqa: E731
        d = self.raw("/api/imports/file", book({"PT 140": tab(6, "Wrong"), "PT 141": tab(4, "Right"), "Plan": [["Week", "Goal"], ["1", "Read"], ["2", "Rest"]], "Old": tab(3, "Wrong")}, hidden=("Old",)), "a.xlsx", "7Sage")["draft"]
        self.assertEqual((d["rows"], d["ready"], d["missed"]), (10, 10, 6))
        self.assertEqual(self.left(d), {"On the tab “Plan”, which is laid out in another way. Bring it by itself.": 2, "On the hidden tab “Old”.": 4})
        self.save(d, fixed={"at": "2026-12-01"})
        self.assertEqual({json.loads(a["source_json"])["test"] for a in self.answers()}, {"PT 140", "PT 141"})

    def test_more_than_one_table_on_a_page(self):
        t = lambda n, res, first="No.": {"columns": [first, "Topic", "Result"], "rows": [{first: str(i + 1), "Topic": "Flaw", "Result": res} for i in range(n)]}  # noqa: E731
        d = self.call("POST", "/api/imports/paste", {"text": "", "source": "7Sage", "tables": [t(6, "Correct"), t(4, "Incorrect"), {"columns": ["Menu", "Link"], "rows": [{"Menu": "Home"}] * 3, "cut": 0}]})["draft"]
        self.assertEqual((d["ready"], d["missed"], sum(self.left(d).values())), (10, 4, 3))

    def test_averages_is_a_topic(self):
        c, r = ["Date", "Topic", "Result"], [["2026-12-01", "Averages", "Incorrect"], ["2026-12-01", "Overall structure", "Incorrect"], ["2026-12-01", "Flaw", "Correct"], ["Total", "", "33%"], ["Overall", "3", "1/3"]]
        for d in self.every(c, r):
            self.assertEqual(self.left(d), {"Not a question type we know.": 2, "A line of totals, not an answer.": 2})
            d = self.call("POST", f"/api/imports/{d['id']}/check", {"mapping": d["mapping"] | {"values": {"type": {"Averages": "lr.flaw", "Overall structure": "rc.main_point"}}}})
            self.assertEqual((d["ready"], d["missed"]), (3, 2))

    def test_a_quote_that_never_closes(self):
        rows = "".join(f"2026-12-0{i + 2},Flaw,Wrong,\n" for i in range(6))
        for t in ('Date,Topic,Result,Note\n2026-12-01,Flaw,Wrong,"I misread it\n' + rows, 'Date,Topic,Result,Note\n2026-12-01,Flaw,Wrong,"one\n' + rows.replace("Wrong,", 'Wrong,"two', 1)):
            for d in (self.raw("/api/imports/file", t.encode(), "a.csv", "7Sage")["draft"], self.paste(t.replace(",", "\t")), self.call("POST", "/api/imports", {"name": "a", "text": t, "source": "7Sage"})):
                self.assertEqual((d["rows"], d["missed"], self.left(d)), (7, 7, {}))
        fine = 'Date,Topic,Result,Note\n2026-12-01,Flaw,Wrong,"two lines,\nand a comma"\n2026-12-02,Flaw,Right,\n'
        d = self.raw("/api/imports/file", fine.encode(), "a.csv", "7Sage")["draft"]
        self.assertEqual((d["rows"], d["ready"], d["sample"][0]["Note"]), (2, 2, "two lines, and a comma"))

    def test_past_the_most_rows(self):
        was, incoming.MAX_ROWS = incoming.MAX_ROWS, 50
        try:
            for d in self.every(*[["Date", "Topic", "Result"], [["2026-12-01", "Flaw", "Wrong"]] * 60]):
                self.assertEqual((d["rows"], list(self.left(d).values())), (50, [10]))
        finally:
            incoming.MAX_ROWS = was

    def test_cells_that_do_not_line_up(self):
        d = self.raw("/api/imports/file", b"Date,Topic,Result\n2026-12-01,Flaw, hard one,Wrong\n2026-12-02,Flaw,Wrong\n2026-12-03,Flaw,Wrong\n", "a.csv", "7Sage")["draft"]
        self.assertEqual((d["ready"], list(self.left(d).values())), (2, [1]))

    def test_the_count_is_kept_after_saving(self):
        d = self.by("csv", ["Date", "Topic", "Result"], [["2026-12-01", "Flaw", "Wrong"]] + [["2026-12-01", "Flaw", "?"]] * 250)
        self.assertEqual((self.save(d)["left_out"]), [{"why": "Not right or wrong.", "rows": 250}])

    def test_difficulty_after_the_number(self):
        for order in ("{n}\n{d}\nFlaw\n{r}{t}", "{n}\n{r}\n{d}\nFlaw{t}"):
            for uneven in (0, 1):
                res = ["Incorrect", "Correct", "Incorrect", "Incorrect", "Correct", "Correct"]
                d = self.paste("\n".join(order.format(n=i + 1, d=[3, 1, 2, 5, 4, 1][i], r=res[i], t="\n1:20" if uneven and i == 1 else "") for i in range(6)))
                self.assertEqual(d["ready"], 6, d["left_out"])
                self.assertEqual(self.saved(d, fixed={"at": "2026-12-01"}), [int(r == "Correct") for r in res], (order, uneven))


class Smaller(Doubt):
    def test_a_hash_is_the_number(self):
        c, r = ["#", "Topic", "Result"], [[str(i + 1), "Flaw", "Wrong"] for i in range(4)]
        for way in self.ALL:
            with self.subTest(way):
                self.save(self.by(way, c, r), fixed={"at": "2026-12-01", "set": f"Quiz {way}"})
                self.assertEqual(self.save(self.by(way, c, r), fixed={"at": "2026-12-09", "set": f"Quiz {way}"})["added"], 0)

    def test_a_longer_list_with_no_name(self):
        rows = [[str(i + 1), ways.TYPES[i % 5], "Wrong" if i % 3 else "Right"] for i in range(12)]
        c = ["No.", "Topic", "Result"]
        for way in ("paste", "extension", "csv"):
            with self.subTest(way):
                first = self.save(self.by(way, c, rows[:10]), fixed={"at": "2026-12-01"})
                self.assertEqual(first["added"], 10)
                m = {"fixed": {"at": "2026-12-09"}}
                self.assertIn("10 of these match", self.refused(d := self.by(way, c, rows), **m))
                self.assertEqual(self.save(d, **m, again=False)["added"], 2)
                self.assertEqual(self.save(self.by(way, c, rows), fixed={"at": "2026-12-10"}, again=True)["added"], 12)
                for i in self.call("GET", "/api/imports")["imports"]:
                    self.call("DELETE", f"/api/imports/{i['id']}")

    def test_dates_that_read_two_ways(self):
        c, r = ["Date", "Topic", "Result"], [["01/12/2026", "Flaw", "Wrong"], ["02/12/2026", "Flaw", "Right"]]
        for d in self.every(c, r):
            self.assertEqual((d["ready"], d["asks"]), (0, [{"kind": "dates", "example": "01/12/2026", "month": "2026-01-12", "day": "2026-12-01"}]))
            self.refused(d)
            done = self.save(d, day_first=True, dates_sure=True)
            self.assertEqual({a["answered_at"][:7] for a in self.answers()}, {"2026-12"})
            self.call("DELETE", f"/api/imports/{done['id']}")
        self.assertEqual(self.by("csv", c, r + [["13/12/2026", "Flaw", "Right"]])["dates"]["from"], "2026-12-01")
        self.assertEqual(self.by("csv", c, r + [["12/13/2026", "Flaw", "Right"]])["asks"], [])

    def test_time(self):
        for heading, cell, want in (("Time spent (min)", "2", 120), ("Time spent (min)", "1.5", 90), ("Minutes", "2", 120), ("Time (s)", "2", 2), ("Seconds", "95", 95), ("Time spent", "2", None), ("Time spent", "95", 95), ("Time spent", "1:35", 95), ("time_ms", "95000", 95), ("Time spent", "1.5 min", 90)):
            d = self.by("csv", ["Date", "Topic", "Result", heading], [["2026-12-01", "Flaw", "Wrong", cell]])
            done = self.save(d)
            self.assertEqual(self.answers()[0]["seconds"], want, (heading, cell))
            self.call("DELETE", f"/api/imports/{done['id']}")
        self.save(self.raw("/api/imports/file", book({"A": [["Date", "Topic", "Result", "Time spent"], ["2026-12-01", "Flaw", "Wrong", (95 / 1440, 1)]]}), "a.xlsx", "7Sage")["draft"])
        self.assertEqual(self.answers()[0]["seconds"], 95)      # Excel keeps 1:35 as an hour and 35 minutes

    def test_another_exam(self):
        c, r = ["Exam", "Date", "Topic", "Result"], [["LSAT", "2026-12-01", "Flaw", "Wrong"], ["GMAT", "2026-12-01", "Flaw", "Wrong"], ["SAT", "2026-12-01", "Flaw", "Wrong"]]
        for d in self.every(c, r):
            self.assertEqual((d["ready"], sum(w["rows"] for w in d["left_out"])), (1, 2))
            self.assertNotIn("set", d["mapping"]["columns"])
        self.assertEqual(importer.other_site("gre", "https://gmat.targettestprep.com/x"), "GMAT")
        self.assertIsNone(importer.other_site("gre", "https://gre.targettestprep.com/gmat"))
        self.call("POST", "/api/ext/results", {"url": "https://gmat.targettestprep.com/x", "tables": []}, want=401)
        key = self.call("POST", "/api/sites/key", {})["key"]
        got = self.raw("/api/ext/results", json.dumps({"url": "https://gmat.targettestprep.com/x", "tables": []}).encode(), want=409, **{"Origin": "chrome-extension://abc", "X-Import-Key": key, "Sec-Fetch-Site": "cross-site"})
        self.assertEqual(got["error"]["code"], "exam")

    def test_a_draft_from_before_a_switch(self):
        d = self.by("csv", *self.log("Result", ["Wrong", "Right"]))
        self.call("POST", "/api/onboarding", {"exam": "gmat", "stage": "site", "test_date": None, "timezone": "America/New_York"})
        self.assertIn("LSAT", self.refused(d))
        self.assertEqual(self.call("GET", f"/api/imports/{d['id']}")["ready"], 0)

    def test_the_opposite_topic_is_not_certain(self):
        with sets.opened(self.store) as rec:
            self.assertFalse(importer.guess_type(rec, "Cannot be true")[1])
            self.assertEqual([importer.guess_type(rec, w, "LR")[1] for w in ("Must be true", "MBT")], [True, True])
        for d in self.every(["Date", "Topic", "Result"], [["2026-12-01", "Cannot be true", "Wrong"]]):
            self.assertEqual(d["ready"], 0)
