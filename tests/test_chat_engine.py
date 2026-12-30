"""The chat without a real model: a stand-in provider, a stand-in `claude`, and a stand-in Anthropic server."""
import json
import stat
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from smudge import store as app_store
from smudge.chat import Chat, ChatError, figures, intake
from smudge.chat import store as chat_store
from smudge.chat.adapter import SYSTEM, SmudgeHost, where
from smudge.chat.providers.base import Done, Provider, ProviderError, explain
from smudge.chat.providers.claude import ClaudeCode
from smudge.chat.providers.direct import Anthropic
from smudge.chat.toolserver import ToolServer

CARD = {"kind": "question", "question": {"stem": "Laconic means", "choices": [{"id": "A", "text": "brief"}, {"id": "B", "text": "rude"}], "key": "A", "explanation": {"key_step": "few words"}}}


class Host:
    def __init__(self, folder):
        self.folder, self.lock_why, self.st = folder, None, app_store.Store(folder)

    def connect(self): return self.st.connect()
    def transaction(self): return self.st.transaction()
    def locked(self): return self.lock_why
    def system(self): return "Be brief."
    def tools(self): return [{"name": n, "description": n, "schema": {"type": "object"}} for n in ("show", "read")]
    def call(self, name, args, thread): return f"{name} ok", False
    def label(self, name, args): return name
    def question(self, qid): return None
    def answer(self, qid, picked): return {}
    def default(self): return {}


class Fake(Provider):
    """Does what `script` says for each message."""

    def __init__(self, pid, script):
        self.id = self.name = pid
        self.script, self.asks = script, []

    def status(self):
        return {"id": self.id, "name": self.id, "installed": True, "signed_in": True, "models": [{"id": "m1", "name": "M"}], "default": "m1"}

    def run(self, ask, turn):
        self.asks.append(ask)
        return self.script(ask, turn) or Done("done", ask.ref or f"{self.id}-ref", {"prompt": 10, "cached": 0, "output": 2, "window": 0})


def say(text):
    return lambda ask, turn: turn.text(text)


class ChatCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=sys.platform == "win32")          # a sign-in check still ending in it keeps it there
        self.host = Host(Path(self.dir.name))
        self.chat = None

    def tearDown(self):
        if self.chat:
            self.chat.close()
        self.dir.cleanup()

    def make(self, *providers):
        self.chat = Chat(self.host, list(providers))
        return self.chat.create({"provider": providers[0].id, "model": "m1"})["id"]

    def events(self, tid): return [e["ev"] for e in self.chat.open(tid)["events"]]

    def until(self, tid, test, seconds=40):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if test():
                return
            time.sleep(0.02)
        self.fail(f"did not happen: {self.events(tid)}")

    def ask(self, tid, text, **more):
        self.chat.send(tid, {"text": text, **more})
        self.until(tid, lambda: tid not in self.chat.running)
        return self.events(tid)


class Engine(ChatCase):
    def test_a_reply_is_stored_and_replays(self):
        tid = self.make(Fake("one", say("Hello.")))
        evs = self.ask(tid, "Hi there", message_id="m1", screen="Question 3")
        self.assertEqual([e["t"] for e in evs], ["user", "title", "turn", "text", "usage", "end"])
        self.chat.send(tid, {"text": "Hi there", "message_id": "m1"})                    # the same tap twice
        self.assertEqual(sum(e["t"] == "user" for e in self.events(tid)), 1)
        self.assertEqual([e for _, e in self.chat.log(tid).after(0)][-1]["t"], "end")
        self.assertTrue(self.chat.providers["one"].asks[0].text.startswith("Hi there"))  # their words first
        self.assertEqual(self.chat.sent(tid, evs[2]["id"])["prompt"], 10)

    def test_the_screen_line_goes_only_when_it_changed(self):
        p = Fake("one", say("ok"))
        tid = self.make(p)
        for s in ("Question 3", "Question 3", "Question 4"):
            self.ask(tid, "x", screen=s)
        self.assertEqual(["On screen" in a.text for a in p.asks], [True, False, True])

    def test_out_of_usage_offers_another_and_carries_on(self):
        def limited(ask, turn): raise explain("Claude", "Claude AI usage limit reached|1893456000", "sign in")
        two = Fake("two", say("Carried on."))
        tid = self.make(Fake("one", limited), two)
        self.chat.status(True)
        self.chat.send(tid, {"text": "Why is B wrong?"})
        self.until(tid, lambda: self.chat.row(tid)["status"] == "needs-you")
        ask = next(e for e in self.events(tid) if e["t"] == "ask")
        self.assertIn("out of usage", ask["title"])
        self.chat.answer(tid, ask["id"], ask["options"][0]["id"])
        self.until(tid, lambda: tid not in self.chat.running)
        self.assertEqual(self.chat.row(tid)["provider"], "two")
        self.assertEqual(self.events(tid)[-1], {"t": "end", "why": "done"})
        self.assertIn("Why is B wrong?", two.asks[0].text)

    def test_a_saved_list_where_nobody_can_answer_is_checked_again(self):
        off = [{"id": "one", "name": "one", "installed": False, "signed_in": False, "models": [], "fix": "Install it."}]
        (self.host.folder / "providers.json").write_text(json.dumps(off), encoding="utf-8")
        self.chat = Chat(self.host, [Fake("one", say("ok"))])                    # installed since the last start
        self.assertTrue(self.chat.status()[0]["signed_in"])
        self.chat._status = off                                                  # and while the app runs
        self.assertTrue(self.chat.status()[0]["signed_in"])
        slow = threading.Event()
        self.chat.providers["one"].status = lambda: slow.wait(5) and {}          # a saved one that works is used at once
        self.chat._status_at = 0
        self.assertTrue(self.chat.status()[0]["signed_in"])
        slow.set()

    def test_a_check_that_ends_after_closing_saves_nothing(self):
        p, begun, go = Fake("one", say("ok")), threading.Event(), threading.Event()
        ready = p.status()
        p.status = lambda: begun.set() or go.wait(5) and ready
        self.chat = Chat(self.host, [p])
        check = threading.Thread(target=self.chat.status, args=(True,))
        check.start()
        self.assertTrue(begun.wait(5))
        self.chat.close()                                                        # does not wait for the slow check
        self.assertTrue(check.is_alive())
        go.set()
        check.join(5)
        self.assertFalse(check.is_alive())
        self.assertFalse((self.host.folder / "providers.json").exists())

    def test_a_lost_session_is_told_the_chat_again(self):
        n = []
        def script(ask, turn):
            n.append(1)
            if len(n) == 2:
                raise ProviderError("gone", kind="lost")
            turn.text(f"reply {len(n)}")
        p = Fake("one", script)
        tid = self.make(p)
        self.ask(tid, "first")
        self.ask(tid, "second")
        self.assertIsNone(p.asks[2].ref)
        self.assertIn("You: reply 1", p.asks[2].history)
        self.assertNotIn("second", p.asks[2].history)

    def test_retry_edit_and_fork(self):
        p = Fake("one", say("ok"))
        tid = self.make(p)
        self.ask(tid, "first", message_id="a")
        self.ask(tid, "second", message_id="b")
        self.chat.retry(tid)
        self.until(tid, lambda: tid not in self.chat.running)
        self.assertIsNone(p.asks[-1].ref)
        self.assertIn("second", p.asks[-1].text)
        fork = self.chat.edit(tid, "b", "third", fork=True)["thread"]
        self.until(fork, lambda: fork not in self.chat.running)
        self.assertEqual([e["text"] for e in self.events(fork) if e["t"] == "user"], ["first", "third"])
        self.chat.edit(tid, "a", "changed")
        self.until(tid, lambda: tid not in self.chat.running)
        self.assertEqual([m["text"] for m in self.chat._past(tid, None)], ["changed", "ok"])

    def test_stop_and_the_queue(self):
        def slow(ask, turn):
            turn.text("start")
            if "slow" in ask.text:
                turn.stopping.wait(5)
                return Done("stopped", "ref")
        tid = self.make(Fake("one", slow))
        self.chat.send(tid, {"text": "slow"})
        self.until(tid, lambda: any(e["t"] == "text" for e in self.events(tid)))
        self.assertTrue(self.chat.send(tid, {"text": "next"})["queued"])
        self.chat.stop(tid)
        self.until(tid, lambda: tid not in self.chat.running)
        self.assertEqual([e["why"] for e in self.events(tid) if e["t"] == "end"], ["stopped", "done"])

    def test_events_another_copy_wrote_do_not_cost_ours(self):
        tid = self.make(Fake("one", say("Hello.")))
        self.ask(tid, "hi")
        log = self.chat.log(tid)
        self.chat.store.put(tid, [(log.seq + 1, "2026-01-01", {"t": "title", "text": "from another copy"})])
        evs = self.ask(tid, "still there?")
        self.assertEqual([e["text"] for e in evs if e["t"] == "user"], ["hi", "still there?"])
        self.assertEqual(sum(e["t"] == "end" for e in evs), 2)

    def test_off_while_the_clock_runs(self):
        tid = self.make(Fake("one", say("ok")))
        self.host.lock_why = "Timed section."
        with self.assertRaises(ChatError) as e:
            self.chat.send(tid, {"text": "help"})
        self.assertEqual((e.exception.status, e.exception.code), (409, "timed"))

    def test_a_question_card_keeps_its_key_until_answered(self):
        p = Fake("one", lambda ask, turn: turn.call("show", {"spec": CARD}) and None)
        tid = self.make(p)
        show = next(e for e in self.ask(tid, "quiz me") if e["t"] == "show")
        self.assertNotIn("key", show["spec"]["question"])
        self.assertNotIn("few words", json.dumps(self.events(tid)))             # nor in the tool row above the card
        self.assertNotIn('"key"', json.dumps(self.events(tid)))
        self.assertFalse(self.chat.answer(tid, show["id"], "B")["correct"])
        again = [e for e in self.events(tid) if e["t"] == "show"][-1]["spec"]["question"]
        self.assertEqual((again["key"], again["picked"]), ("A", "B"))
        self.ask(tid, "ok")
        self.assertIn("picked B, wrong", p.asks[-1].text)

    def test_a_crash_still_closes_the_reply(self):
        def boom(ask, turn): raise RuntimeError("x")
        tid = self.make(Fake("one", boom))
        import contextlib, io
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.ask(tid, "hi")[-1]["why"], "error")

    def test_the_package_makes_the_same_tables_as_our_migrations(self):
        import sqlite3
        con = sqlite3.connect(":memory:")
        chat_store.create(con)
        with self.host.connect() as ours:
            for t in ("chats", "chat_events", "chat_sent", "attachments", "chat_cards"):
                self.assertEqual([r[1] for r in con.execute(f"PRAGMA table_info({t})")], [r[1] for r in ours.execute(f"PRAGMA table_info({t})")], t)


FAKE_CLAUDE = '''#!%s
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m["type"] != "user": continue
    print(json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 1893456000, "rateLimitType": "five_hour"}}))
    print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "result": "You've hit your limit", "usage": {}}), flush=True)
''' % sys.executable


class Providers(ChatCase):
    def test_claude_out_of_usage(self):
        b = Path(self.dir.name, "claude.py")
        b.write_text(FAKE_CLAUDE, encoding="utf-8")
        b.chmod(b.stat().st_mode | stat.S_IXUSR)
        if sys.platform == "win32":                     # no #! there
            p = patch("smudge.chat.providers.base.real", lambda cmd: [sys.executable, *cmd])
            p.start()
            self.addCleanup(p.stop)
        tid = self.make(ClaudeCode(Path(self.dir.name), ToolServer(), str(b)))
        self.chat._status = [{"id": "claude", "installed": True, "signed_in": True, "models": [{"id": "x"}]}]
        self.assertIn("out of usage until", self.ask(tid, "hi")[-1]["error"]["message"])

    def test_closing_stops_what_it_started_too(self):
        """An AI's command is often a small starter. The program behind it holds our pipe, so the last message comes only when that is gone."""
        from smudge.chat.providers.base import Pipe
        gone, up = threading.Event(), threading.Event()
        behind = "import json, time; print(json.dumps({'up': 1}), flush=True); time.sleep(60)"
        p = Pipe([sys.executable, "-c", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {behind!r}])"], Path(self.dir.name), lambda m: (up if m else gone).set())
        self.assertTrue(up.wait(20))
        p.close()
        self.assertTrue(gone.wait(10))

    def test_an_npm_install_on_windows_is_started_without_cmd(self):
        from smudge.chat.providers.base import real
        shim = Path(self.dir.name, "claude.cmd")
        head = '@ECHO off\nIF EXIST "%dp0%\\node.exe" (\n  SET "_prog=%dp0%\\node.exe"\n)\n'
        shim.write_text(head + '"%dp0%\\node_modules\\@anthropic-ai\\claude-code\\bin\\claude.exe"   %*\n', encoding="utf-8")
        self.assertEqual(real([str(shim), "-p", "a\nb"]), [str(Path(self.dir.name, "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")), "-p", "a\nb"])
        shim.write_text(head + '"%_prog%"  "%dp0%\\node_modules\\@openai\\codex\\bin\\codex.js" %*\n', encoding="utf-8")
        Path(self.dir.name, "node.exe").write_text("", encoding="utf-8")
        self.assertEqual(real([str(shim), "x"]), [str(Path(self.dir.name, "node.exe")), str(Path(self.dir.name, "node_modules", "@openai", "codex", "bin", "codex.js")), "x"])
        self.assertEqual(real(["/usr/bin/claude", "x"]), ["/usr/bin/claude", "x"])

    def test_the_anthropic_api_loops_through_tools(self):
        seen = []
        def reply(*events): return b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in events)
        start = {"type": "message_start", "message": {"usage": {"input_tokens": 5}}}
        turns = [reply(start, {"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": "t1", "name": "read", "input": {}}},
                       {"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": '{"id":"q1"}'}}, {"type": "message_delta", "usage": {"output_tokens": 3}}),
                 reply(start, {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                       {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Done."}}, {"type": "message_delta", "usage": {"output_tokens": 2}})]

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200); self.end_headers(); self.wfile.write(turns[len(seen) - 1])
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        p = Anthropic(Path(self.dir.name, "keys.json"))
        p.set_key("k")
        p.base = f"http://127.0.0.1:{srv.server_address[1]}"
        self.assertEqual(Path(self.dir.name, "keys.json").stat().st_mode & 0o077 if sys.platform != "win32" else 0, 0)
        evs = self.ask(self.make(p), "hi")
        srv.shutdown(); srv.server_close()
        self.assertEqual(seen[1]["messages"][-1]["content"][0]["content"], "read ok")
        self.assertEqual([e for e in evs if e["t"] == "usage"][0]["prompt"], 10)
        self.assertEqual([e["delta"] for e in evs if e["t"] == "text"], ["Done."])

    def test_errors_in_plain_words(self):
        for raw, kind in (("You've hit your limit · resets 5pm", "limit"), ("429 RESOURCE_EXHAUSTED", "limit"), ("Your credit balance is too low", "limit"), ("401 invalid x-api-key", "signin"),
                          ("API key not valid. Please pass a valid API key.", "signin"), ("No conversation found with session ID: x", "lost"), ("prompt is too long: 210000 tokens", "size"), ("socket hang up", "other")):
            self.assertEqual(explain("X", raw, "Sign in.").kind, kind, raw)


class Parts(unittest.TestCase):
    def test_figures(self):
        good = {"kind": "geometry", "points": {"A": [0, 0], "B": [4, 0], "C": {"dist": {"A": 3, "B": 5}}}, "segments": [{"ends": ["A", "B"], "label": "4"}, {"ends": ["B", "C"], "label": "5"}],
                "angles": [{"at": "A", "from": "B", "to": "C", "right": True}]}
        self.assertIsNone(figures.check(good))
        self.assertIn("labelled 6", figures.check(good | {"segments": [{"ends": ["A", "B"], "label": "4"}, {"ends": ["B", "C"], "label": "6"}]}))
        self.assertIn("No point is", figures.check(good | {"points": {"A": [0, 0], "B": [10, 0], "C": {"dist": {"A": 3, "B": 5}}}}))
        self.assertIsNone(figures.check({"kind": "plot", "functions": [{"expr": "2sin(x) + |x-3|"}], "regions": [{"where": "y > 2x - 1"}]}))
        self.assertIn("Cannot read", figures.check({"kind": "plot", "functions": [{"expr": "foo(x"}]}))
        self.assertIn("key", figures.check({"kind": "question", "question": CARD["question"] | {"key": "Z"}}))
        for bad in (None, [], "x", {"kind": "geometry"}, {"kind": "chart", "type": "bar", "series": [1]}, {"kind": "geometry", "points": {"A": 3}}):
            self.assertIsInstance(figures.check(bad), str)

    def test_files(self):
        self.assertEqual(intake.accept(b"hello", "a.png")[1], "text/plain")                          # the bytes decide, not the name
        for bad in (b"", b"MZ\x00\x01\x02" * 9):
            with self.assertRaises(intake.IntakeError):
                intake.accept(bad, "x.pdf")
        exif = b"\xff\xe1\x00\x0cExif\0\0GPS!"
        self.assertNotIn(b"GPS!", intake.strip_jpeg(b"\xff\xd8" + exif + b"\xff\xda\x00\x02data"))

    def test_the_page_says_what_is_open(self):
        self.assertEqual(where("Question 14, not answered [question q_12] [set s_9 card 13]"), {"question_id": "q_12", "set_id": "s_9", "pos": 13})

    def test_reading_a_question_says_where_a_checked_one_like_it_is(self):
        with tempfile.TemporaryDirectory() as d:
            st = app_store.Store(Path(d))
            st.load_packs()
            st.set_profile("gre", test_date=None)
            host, chat = SmudgeHost(st), {"id": "c1", "last_screen": None, "about_json": None}
            out = json.loads(host.call("read", {"id": "gre-tc-amendments"}, chat)[0])
            self.assertIn("checked", out["one_like_it"])
            made = json.loads(host.call("act", {"do": "like", "args": {"question_id": "gre-tc-amendments"}}, chat)[0])
            self.assertEqual(len(made["questions"]), 1)
            self.assertNotIn("one_like_it", json.loads(host.call("screen", {}, chat)[0]))

    def test_a_typed_question_is_asked_in_words(self):
        with tempfile.TemporaryDirectory() as d:
            st = app_store.Store(Path(d))
            st.load_packs()
            st.set_profile("gre", test_date=None)
            chat = Chat(SmudgeHost(st), [Fake("one", say("ok"))])
            self.addCleanup(chat.close)
            with st.connect() as con:
                typed = con.execute("SELECT id FROM questions WHERE exam_id = 'gre' AND response_json LIKE '%number%' LIMIT 1").fetchone()[0]
            said, failed, _ = chat.prepare_figure({"spec": {"kind": "question", "question_id": typed}})
            self.assertTrue(failed)
            self.assertIn("typed", said)
            self.assertIn('do: "answer"', said)
            self.assertIn("no question with that id", chat.prepare_figure({"spec": {"kind": "question", "question_id": "nope"}})[0])

    def test_the_prompt_stays_short(self):
        self.assertLess(len(SYSTEM.split()), 165)


if __name__ == "__main__":
    unittest.main()
