import json
import os
import subprocess
import sys
import re
import tempfile
import tomllib
import unittest
import zipfile
from io import BytesIO
from pathlib import Path

from smudge import brand, mcp
from smudge.connect import bundle, cards
from smudge.store import Store

ROOT = Path(__file__).resolve().parent.parent

UI = {"extensions": {mcp.UI: {"mimeTypes": [cards.MIME]}}}
SECRETS = ("CANARY-STEP", "CANARY-TRAP", "CANARY-FULL", "CANARY-WHY", "CANARY-ORIGIN")


def item(i, type_="quant.algebra", **over):
    return {"id": f"gre-t-{i}", "exam": "gre", "section": "quant", "type": type_, "difficulty": 2, "response": {"kind": "one"}, "stem": f"Which number comes after {i} when counting up by ones?",
            "choices": [{"id": "A", "text": f"{i + 2}"}, {"id": "B", "text": f"{i + 1}"}, {"id": "C", "text": f"{i + 7}"}], "key": "B",
            "explanation": {"key_step": "CANARY-STEP", "trap": "CANARY-TRAP", "full": "CANARY-FULL", "per_choice": {"A": "CANARY-WHY"}},
            "source": {"name": "Test", "licence": "CC BY 4.0", "origin": "original"}, "key_origin": {"method": "computed", "detail": "CANARY-ORIGIN"}} | over


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))
        self.store.set_profile("gre")
        with self.store.transaction() as con:
            for i in range(10, 14):
                self.store.put_item(con, item(i))
            self.store.put_item(con, item(90, "quant.geometry", response={"kind": "many"}, key=["A", "C"]))
        self.s = mcp.Session()

    def tearDown(self):
        self.tmp.cleanup()

    def rpc(self, method, params=None, s=None):
        return mcp.handle_rpc(self.store, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, s or self.s)

    def hello(self, name="claude-ai", caps=UI):
        return self.rpc("initialize", {"protocolVersion": "2025-06-18", "clientInfo": {"name": name, "version": "1"}, "capabilities": caps})["result"]

    def call(self, name, **a):
        return self.rpc("tools/call", {"name": name, "arguments": a})["result"]

    def row(self, sql, *a):
        with self.store.connect() as con:
            return [tuple(r) for r in con.execute(sql, a)]


class Mcp(Base):
    def test_question_then_answer_on_a_card(self):
        r = self.hello()
        self.assertEqual(r["protocolVersion"], "2025-06-18")
        self.assertLess(len(r["instructions"].split()), 120)
        tools = {t["name"]: t for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertEqual(tools["show"]["_meta"]["ui"]["resourceUri"], self.rpc("resources/list")["result"]["resources"][0]["uri"])
        self.assertEqual(tools["submit_answer"]["_meta"]["ui"]["visibility"], ["app"])         # the model cannot answer to find the key

        seen = set()
        for _ in range(4):
            out = self.call("show", topic="Algebra")
            self.assertFalse(out["isError"], out)
            raw = json.dumps(out)
            for c in (*SECRETS, '"key"', '"explanation"'):
                self.assertNotIn(c, raw)
            q = out["structuredContent"]["cards"][0]["question"]
            seen.add(q["id"])
        self.assertEqual(len(seen), 4)                                                          # asking again deals another
        self.assertEqual(self.row("SELECT count(*) FROM sets WHERE closed_at IS NULL"), [(1,)])  # and leaves one to continue, not four
        self.assertEqual(self.call("show", topic="Algebra")["structuredContent"]["kind"], "none")

        out = self.call("show", topic="geometry")["structuredContent"]
        a = self.call("submit_answer", set_id=out["set_id"], pos=0, given=["A", "C"], seconds=31, request="tap-1")
        self.assertEqual((a["structuredContent"]["correct"], a["structuredContent"]["reveal"]["key"]), (True, ["A", "C"]))
        again = self.call("submit_answer", set_id=out["set_id"], pos=0, given=["B"], request="tap-1")
        self.assertTrue(again["structuredContent"]["correct"])                                  # final
        self.assertEqual(self.row("SELECT correct, seconds, first_sight, aided FROM answers"), [(1, 31, 1, 0)])

    def test_text_apps_pass_on_what_was_typed(self):
        self.hello("claude-code", {})
        tools = {t["name"]: t for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertNotIn("_meta", tools["submit_answer"])
        out = self.call("show", topic="quant.geometry")
        text = out["content"][0]["text"]
        self.assertIn("Pick all that apply.", text)
        self.assertIn("A) 92", text)
        self.assertNotIn("structuredContent", out)                                              # Claude Code would show the model that and drop the words
        sid = self.row("SELECT id FROM sets")[0][0]
        self.assertIn(f"set_id {sid}", text)
        for c in SECRETS:
            self.assertNotIn(c, json.dumps(out))
        self.assertTrue(self.call("submit_answer", set_id=sid, given="a, x")["isError"])
        self.assertEqual(self.row("SELECT count(*) FROM answers"), [(0,)])
        a = self.call("submit_answer", set_id=sid, given="a, b", helped=True)
        self.assertIn("Wrong. Saved. The key is A, C.", a["content"][0]["text"])
        self.assertIn("CANARY-FULL", a["content"][0]["text"])
        self.assertEqual(self.row("SELECT correct, aided FROM answers"), [(0, 1)])
        self.assertEqual(self.row("SELECT id, name, calls FROM mcp_clients"), [("claude-code", "Claude Code", 3)])

    def test_off_while_a_clock_runs(self):
        self.hello()
        sid = self.call("show")["structuredContent"]["set_id"]
        with self.store.connect() as con:
            con.execute("INSERT INTO sections(id, set_id, section, name, seconds, state, started_at, deadline_at) VALUES ('x', ?, 'quant', 'Quant', 60, 'running', '2026-01-01T00:00:00+00:00', '2099-01-01T00:00:00+00:00')", (sid,))
        for name, a in (("show", {}), ("submit_answer", {"set_id": sid, "given": "A"}), ("search", {"query": "number"}), ("read", {"id": "gre-t-10"})):
            out = self.call(name, **a)
            self.assertTrue(out["isError"], name)
            self.assertIn("timed section", out["content"][0]["text"])

    def test_figures(self):
        self.hello()
        ok = self.call("show", figure={"kind": "numberline", "min": 0, "max": 5, "points": [{"at": 2}]}, title="Two")
        self.assertEqual(ok["structuredContent"]["figure"]["kind"], "numberline")
        for bad in ({"kind": "mermaid", "source": "graph TD"}, {"kind": "numberline"}, {"kind": "nope"}, "x"):
            self.assertTrue(self.call("show", figure=bad)["isError"], bad)
        self.assertEqual(self.call("show", figure={"kind": "question", "question_id": "gre-t-11"})["structuredContent"]["cards"][0]["question"]["id"], "gre-t-11")

    def test_learning_is_saved_once_and_signed(self):
        self.hello()
        for _ in range(2):
            self.assertFalse(self.call("save_learning", text="Flips the sign when dividing by a positive.", topic="algebra")["isError"])
        self.assertEqual(self.row("SELECT kind, by, topic FROM notes"), [("learned", "Claude", "quant.algebra")])
        self.assertTrue(self.call("save_learning", text="x" * 301)["isError"])

    def test_no_tool_gives_a_key_early(self):
        """Every tool, on a question not answered and on one waiting to be tried again."""
        self.hello()
        sid = self.call("show", topic="algebra")["structuredContent"]["set_id"]
        qid = self.row("SELECT question_id FROM cards WHERE set_id = ?", sid)[0][0]

        def all_tools():
            for name, a in (("read", {"id": qid}), ("search", {"query": "number"}), ("search", {"query": "CANARY"}), ("screen", {}), ("progress", {}), ("progress", {"topic": "algebra"}), ("show", {"question_id": qid}),
                            ("act", {"do": "answer", "set_id": sid, "given": "A"}), ("act", {"do": "set", "topic": "algebra", "n": 2})):
                out = json.dumps(self.call(name, **a))
                for c in SECRETS:
                    self.assertNotIn(c, out, f"{name} {a}")
        all_tools()
        self.assertEqual(self.row("SELECT count(*) FROM answers"), [(0,)])
        sid = self.call("show", question_id=qid)["structuredContent"]["set_id"]
        self.assertFalse(self.call("submit_answer", set_id=sid, given="A")["structuredContent"]["correct"])
        self.assertIn("CANARY-FULL", json.dumps(self.call("read", id=qid)))                       # just answered: they may talk about it
        with self.store.connect() as con:                                                       # three days on, the redo is due
            for t, c in (("answers", "answered_at"), ("exposures", "at")):
                con.execute(f"UPDATE {t} SET {c} = strftime('%Y-%m-%dT%H:%M:%S+00:00', {c}, '-3 days')")
        from smudge import record
        record._kept.clear()                                                                    # answers never change in the app, so it keeps them
        all_tools()

    def test_words_logs_and_chats(self):
        self.hello()
        self.assertFalse(self.call("act", do="words", words=[{"word": "laconic", "meaning": "using few words"}])["isError"])
        out = self.call("act", do="log", answers=[{"site": "Example Prep", "topic": "geometry", "correct": False}])
        self.assertFalse(out["isError"], out)
        self.assertEqual(self.row("SELECT a.correct, q.type FROM answers a JOIN questions q ON q.id = a.question_id"), [(0, "quant.geometry")])
        self.assertIn("laconic", self.call("search", query="laconic")["content"][0]["text"])
        from smudge.connect import chats
        from tests.test_connect_chats import CLAUDE, packed
        x = chats.read(self.store, "e.zip", packed({"conversations.json": CLAUDE}))
        chats.keep(self.store, x["id"], [c["id"] for c in x["chats"]])
        found = json.loads(self.call("search", query="widen", kind="chat")["content"][0]["text"])["found"]
        self.assertIn("Tutor: Find the gap.", self.call("read", id=found[0]["id"])["content"][0]["text"])

    def test_first_run_and_odd_messages(self):
        with tempfile.TemporaryDirectory() as d:
            out = mcp.handle_rpc(Store(Path(d)), {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "show"}})["result"]
            self.assertIn("No test is chosen yet.", out["content"][0]["text"])
        self.assertIsNone(mcp.handle_rpc(self.store, {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(self.rpc("nope")["error"]["code"], -32601)
        self.assertEqual(mcp.handle_rpc(self.store, [])["error"]["code"], -32600)
        self.assertTrue(self.call("show", topic="astrology")["isError"])
        self.assertTrue(self.call("nope")["isError"])
        self.assertEqual(self.rpc("resources/read", {"uri": "ui://other"})["error"]["code"], -32002)

    def test_card_is_one_file_under_a_megabyte(self):
        c = self.rpc("resources/read", {"uri": cards.URI})["result"]["contents"][0]
        self.assertEqual(c["mimeType"], "text/html;profile=mcp-app")
        self.assertLess(len(c["text"].encode()), 1_000_000)
        shipped = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["package-data"]["smudge"]
        self.assertTrue({"connect/card.html", "connect/icon.png"} <= set(shipped))
        self.assertNotRegex(c["text"][:400_000], r'<(script|link)[^>]+(src|href)=')

    def test_session_survives_http(self):
        s = mcp.Session.of({"clientInfo": {"name": "codex-mcp-client"}, "capabilities": UI})
        b = mcp.Session.from_token(s.token())
        self.assertEqual((b.id, b.name, b.ui), ("codex", "Codex", True))
        self.assertEqual(mcp.Session.from_token("../x").id, "other")

    def test_tools_are_small(self):
        self.assertLess(len(json.dumps(mcp.TOOLS)), 7000)


class Stdio(Base):
    def talk(self, cmd, env):
        msgs = [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "claude-code"}}}, {"method": "notifications/initialized"},
                {"id": 2, "method": "tools/call", "params": {"name": "show", "arguments": {"topic": "geometry"}}}]
        p = subprocess.run(cmd, input="".join(json.dumps({"jsonrpc": "2.0"} | m) + "\n" for m in msgs) + "junk\n", capture_output=True, encoding="utf-8", timeout=60, env=env, cwd="/")
        lines = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual([x.get("id") for x in lines], [1, 2, None], p.stderr[-500:])
        return lines[1]["result"]

    def test_copy_beside_the_records(self):
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", brand.HOME_ENV)}
        run = bundle.refresh(self.store, create=True)
        self.assertFalse(self.talk([sys.executable, str(run)], env)["isError"])
        needs = [d for d in tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"] if d.startswith("tzdata")]
        with zipfile.ZipFile(BytesIO(bundle.build())) as z:                                     # Windows has no time zones: without these every question fails there
            self.assertEqual(tomllib.loads(z.read("pyproject.toml").decode())["project"]["dependencies"], needs)
        self.assertIn(f'# dependencies = ["{needs[0]}"]', run.read_text(encoding="utf-8"))
        extra = bundle.beside(self.store) / "smudge" / "old.py"
        extra.write_text("", encoding="utf-8")
        self.assertTrue(bundle.refresh(self.store) and extra.exists())                          # current: nothing to do
        (bundle.beside(self.store) / "stamp").write_text("older", encoding="utf-8")
        bundle.refresh(self.store)
        self.assertFalse(extra.exists())

    def test_bundle_runs_from_a_folder(self):
        data = bundle.build(self.store.data_dir)
        self.assertEqual(data, bundle.build(self.store.data_dir))
        with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(BytesIO(data)) as z:
            z.extractall(d)
            m = json.loads((Path(d) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(m["server"]["mcp_config"]["env"], {brand.HOME_ENV: str(self.store.data_dir)})
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | m["server"]["mcp_config"]["env"]
            self.assertFalse(self.talk([sys.executable, str(Path(d) / m["server"]["entry_point"])], env)["isError"])


class Start(unittest.TestCase):
    """Someone who installed only the plugin: no page has ever been open, and no test is chosen."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.store = Store(Path(self.tmp.name))
        self.store.load_packs()

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, name, **a):
        r = mcp.handle_rpc(self.store, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": a}}, mcp.Session())["result"]
        return r["isError"], r["content"][0]["text"]

    def test_from_nothing_to_a_first_question(self):
        bad, said = self.call("show")
        self.assertTrue(bad and "call start" in said, said)
        bad, said = self.call("start")
        self.assertTrue(bad and "LSAT [lsat]" in said and "cpa-far" not in said, said)
        bad, said = self.call("start", exam="cpa")                      # kept back for now: data/shown.json
        self.assertTrue(bad and "There is no test called cpa" in said, said)
        self.assertIsNone(self.store.get_profile())                     # a question back sets nothing
        self.assertTrue(self.call("start", exam="lsat", test_date="next spring")[0])
        bad, said = self.call("start", exam="LSAT", test_date="2027-02-12")
        self.assertFalse(bad, said)
        self.assertEqual((self.store.get_profile()["exam_id"], self.store.get_profile()["test_date"]), ("lsat", "2027-02-12"))
        bad, said = self.call("show")
        self.assertTrue(not bad and "set_id" in said, said)

    def test_a_chat_never_changes_a_chosen_test(self):
        self.call("start", exam="lsat")
        self.assertIn("The test here is the LSAT", self.call("start", exam="gre")[1])
        self.assertEqual(self.store.get_profile()["exam_id"], "lsat")

    def test_the_page_opens_once_and_outlives_the_call(self):
        import json
        import os
        import subprocess
        from unittest import mock
        from urllib.request import urlopen
        self.call("start", exam="lsat")
        real, ran = subprocess.Popen, []
        with mock.patch.dict(os.environ, {"BROWSER": "true"}), mock.patch("smudge.connect.start.subprocess.Popen", lambda *a, **k: ran.append(real(*a, **k)) or ran[-1]):          # no window while testing, and none left running after
            bad, said = self.call("start", page=True)
            self.assertFalse(bad, said)
            self.assertIn(f"end process {ran[0].pid}", said)
            try:
                url = json.loads((Path(self.tmp.name) / "running.json").read_text(encoding="utf-8"))["url"]
                with urlopen(url) as r:
                    self.assertIn(b"<html", r.read())
                self.assertNotIn("end process", self.call("start", page=True)[1])           # a second ask finds the first
            finally:
                for p in reversed(ran):
                    p.terminate()
                    p.wait()


if __name__ == "__main__":
    unittest.main()
