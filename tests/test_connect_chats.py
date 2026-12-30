import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from smudge.connect import chats
from smudge.store import Store

ROOT = "00000000-0000-4000-8000-000000000000"
CLAUDE = [
    {"uuid": "c-1", "name": "Weaken questions", "created_at": "2026-12-01T10:00:00Z", "updated_at": "2026-12-01T10:09:00Z", "new_field": 1, "chat_messages": [
        {"uuid": "a", "parent_message_uuid": ROOT, "sender": "human", "text": "", "content": [{"type": "text", "text": "Help with my LSAT"}], "created_at": "2026-12-01T10:00:00Z", "attachments": [{"file_name": "page.pdf"}]},
        {"uuid": "b1", "parent_message_uuid": "a", "sender": "assistant", "content": [{"type": "text", "text": "left behind"}], "created_at": "2026-12-01T10:01:00Z"},
        {"uuid": "b2", "parent_message_uuid": "a", "sender": "assistant", "content": [{"type": "thinking", "thinking": "hidden"}, {"type": "tool_use", "input": {}}, {"type": "text", "text": "Find the gap."}, {"type": "text", "text": "Then widen it \U0001f642."}], "created_at": "2026-12-01T10:02:00Z"},
    ]},
    {"uuid": "c-2", "name": "Dinner", "created_at": "2026-12-02T10:00:00Z", "updated_at": "2026-12-02T10:00:00Z", "chat_messages": [
        {"uuid": "z", "sender": "human", "text": "Chickpeas?", "created_at": "2026-12-02T10:00:00Z"}]},
    {"uuid": "c-3", "name": "Empty", "chat_messages": []},
    "not a chat",
]


def node(i, parent, role, text, **m):
    return {"id": i, "parent": parent, "children": [], "message": {"author": {"role": role}, "create_time": 1764583200.5, "content": {"content_type": "text", "parts": [text]}} | m}


GPT = [{"id": "g-1", "conversation_id": "g-1", "title": "Algebra", "create_time": 1764583200, "update_time": 1764583300, "current_node": "4", "mapping": {
    "0": {"id": "0", "parent": None, "message": None}, "1": node("1", "0", "system", "secret prompt"), "2": node("2", "1", "user", "quiz me on GRE inequalities"),
    "x": node("x", "2", "assistant", "old try"), "3": node("3", "2", "assistant", "search()", recipient="browser"),
    "4": node("4", "3", "assistant", "Flip the sign\ue200cite\ue202turn0\ue201 when negative.", metadata={"model_slug": "gpt-x"}),
}}]


def packed(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, v in files.items():
            z.writestr(n, v if isinstance(v, str) else json.dumps(v))
    return b.getvalue()


class Chats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))
        self.store.set_profile("lsat")

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self, sql, *a):
        with self.store.connect() as con:
            return [tuple(r) for r in con.execute(sql, a)]

    def test_nothing_is_saved_until_chats_are_picked(self):
        x = chats.read(self.store, "e.zip", packed({"data/conversations.json": CLAUDE, "users.json": []}))
        self.assertEqual([(c["title"], c["study"], c["have"], c["messages"]) for c in x["chats"]], [("Dinner", False, False, 1), ("Weaken questions", True, False, 2)])
        self.assertEqual((x["source"], x["skipped"]), ("Claude", 2))
        self.assertEqual(self.rows("SELECT count(*) FROM chats UNION ALL SELECT count(*) FROM imports"), [(0,), (0,)])
        for f in Path(self.tmp.name).rglob("*"):
            if f.is_file():
                self.assertNotIn(b"Chickpeas", f.read_bytes())

        got = chats.keep(self.store, x["id"], [x["chats"][1]["id"]])
        self.assertEqual(got, {"threads": 1, "notes": 0})
        self.assertEqual(self.rows("SELECT title, provider, json_extract(source_json, '$.url') FROM chats"), [("Weaken questions", "claude", "https://claude.ai/chat/c-1")])
        evs = [json.loads(e) for e, in self.rows("SELECT ev_json FROM chat_events ORDER BY seq")]
        self.assertEqual([e["t"] for e in evs], ["user", "turn", "text", "end"])
        self.assertEqual(evs[0]["attachments"][0]["name"], "page.pdf")
        self.assertEqual(evs[2]["delta"], "Find the gap.\n\nThen widen it \U0001f642.")         # the branch they ended on, words only

    def test_again_replaces_and_undo_removes(self):
        first = chats.read(self.store, "a.zip", packed({"conversations.json": CLAUDE}))
        ids = [c["id"] for c in first["chats"]]
        chats.keep(self.store, first["id"], ids)
        newer = json.loads(json.dumps(CLAUDE[:2]))
        newer[1]["chat_messages"].append({"uuid": "y", "sender": "assistant", "text": "Stew.", "created_at": "2026-12-03T10:00:00Z"})
        x = chats.read(self.store, "b.zip", packed({"conversations.json": newer}))
        self.assertTrue(all(c["have"] for c in x["chats"]))
        chats.keep(self.store, x["id"], [chats.chat_id("Claude", "c-2")])
        self.assertEqual(self.rows("SELECT count(*) FROM chats"), [(2,)])
        self.assertEqual(self.rows("SELECT count(*) FROM chat_events WHERE thread_id = ?", chats.chat_id("Claude", "c-2")), [(4,)])
        self.assertEqual([(k["id"], k["threads"]) for k in chats.kept(self.store)], [(x["id"], 1), (first["id"], 1)])
        self.assertEqual(chats.drop(self.store, x["id"]), 1)
        self.assertEqual(self.rows("SELECT id FROM chats"), [(chats.chat_id("Claude", "c-1"),)])
        with self.assertRaises(chats.ExportError):
            chats.drop(self.store, x["id"])

    def test_chatgpt_shards_and_branch(self):
        two = [GPT[0] | {"id": "g-2", "conversation_id": "g-2"}]
        x = chats.read(self.store, "g.zip", packed({"conversations-000.json": GPT, "conversations-001.json": two, "chat.html": "<html>"}))
        self.assertEqual((x["source"], len(x["chats"]), x["chats"][0]["study"]), ("ChatGPT", 2, True))
        chats.keep(self.store, x["id"], [chats.chat_id("ChatGPT", "g-1")])
        said = [e.get("text") or e.get("delta") for e in (json.loads(e) for e, in self.rows("SELECT ev_json FROM chat_events ORDER BY seq")) if e["t"] in ("user", "text")]
        self.assertEqual(said, ["quiz me on GRE inequalities", "Flip the sign when negative."])
        self.assertEqual(self.rows("SELECT model FROM chats"), [("gpt-x",)])

    def test_small_chunks_read_the_same(self):
        raw = json.dumps(CLAUDE, ensure_ascii=False, indent=1).encode()
        self.assertEqual(list(chats.elements(io.BytesIO(raw), 7)), CLAUDE)
        self.assertEqual(list(chats.elements(io.BytesIO(b" [ ] "))), [])
        for bad in (raw[:-40], b"", b'{"a": 1}', b"<html>"):
            with self.assertRaises(chats.ExportError):
                list(chats.elements(io.BytesIO(bad)))

    def test_wrong_files_say_what_to_do(self):
        for data in (packed({"photo.txt": "x"}), b"PK\x03\x04junk", packed({"conversations.json": []}), b"hello"):
            with self.assertRaises(chats.ExportError) as e:
                chats.read(self.store, "x", data)
            self.assertTrue(e.exception.fix)
        with self.assertRaises(chats.ExportError):
            chats.keep(self.store, "gone", ["a"])


if __name__ == "__main__":
    unittest.main()
