import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from smudge import mcp
from smudge.connect import bundle, clients
from smudge.server import create_server
from smudge.store import Store
from tests.test_connect_chats import CLAUDE, packed


class ConnectApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name).resolve()
        self.store = Store(self.home / "records")
        self.store.set_profile("gre")
        for p in (mock.patch.object(clients, "HOME", self.home), mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(self.home / "cc"), "CODEX_HOME": str(self.home / "cx")})):
            p.start()
            self.addCleanup(p.stop)
        self.srv, self.secrets = create_server(self.store, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def send(self, method, path, body=None, **headers):
        data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(f"http://127.0.0.1:{self.srv.server_address[1]}{path}", data, headers, method=method)
        try:
            with urllib.request.urlopen(r) as f:
                raw = f.read()
                return f.status, json.loads(raw) if f.headers["Content-Type"].startswith("application/json") else raw, f.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"null"), e.headers

    def job(self, j):
        for _ in range(200):
            s = self.send("GET", f"/api/jobs/{j['job']}")[1]
            if s["state"] != "running":
                return s
            time.sleep(0.02)
        self.fail("job did not end")

    def test_the_command_to_paste_keeps_its_dashes_in_powershell(self):
        with mock.patch.object(clients.sys, "platform", "win32"):
            self.assertEqual(clients.shell(["codex", "mcp", "add", "x", "--", "C:\\Jo M\\uv.exe", "run", "--script"]), 'codex mcp add x "--" "C:\\Jo M\\uv.exe" run --script')

    def test_steps_and_status(self):
        self.assertIsNone(bundle.refresh(self.store))                           # nothing is copied until someone looks at the steps
        c = {x["id"]: x for x in self.send("GET", "/api/connect")[1]["clients"]}
        self.assertEqual(list(c), ["claude-code", "codex", "claude-desktop", "chatgpt", "antigravity"])
        self.assertIn(str(self.store.data_dir / "connector"), c["codex"]["steps"][0]["command"])
        self.assertFalse(any(x["connected"] or x["last_used_at"] for x in c.values()))
        (self.home / "cc").mkdir(), (self.home / "cx").mkdir()
        (self.home / "cc/.claude.json").write_text(json.dumps({"mcpServers": {"smudge": {}}}), encoding="utf-8")
        (self.home / "cx/config.toml").write_text("[mcp_servers.smudge]\ncommand = 'x'\n", encoding="utf-8")
        c = {x["id"]: x for x in self.send("GET", "/api/connect")[1]["clients"]}
        self.assertTrue(c["claude-code"]["connected"] and c["codex"]["connected"])
        (self.home / "cx/config.toml").write_text('[plugins."smudge@smudge"]\nenabled = true\n', encoding="utf-8")
        self.assertTrue({x["id"]: x for x in self.send("GET", "/api/connect")[1]["clients"]}["codex"]["connected"])      # as a plugin
        (self.home / "cx/config.toml").write_text("not toml [", encoding="utf-8")
        self.assertEqual(self.send("GET", "/api/connect")[0], 200)

    def test_the_plugin_starts_the_same_file_in_every_app(self):
        root = Path(clients.__file__).parents[3]
        starts = [json.loads((root / f).read_text(encoding="utf-8"))["mcpServers"]["smudge"]["command"] for f in ("mcp.json", "mcp_config.json", ".claude-plugin/plugin.json")]
        self.assertEqual({x.split("connectors/")[1] for x in starts}, {"plugin/start"})
        self.assertTrue((root / "connectors/plugin/start").is_file() and (root / "connectors/plugin/start.cmd").is_file())
        if os.name != "nt":
            self.assertTrue(os.access(root / "connectors/plugin/start", os.X_OK))
        a, b = (json.loads((root / f).read_text(encoding="utf-8")) for f in ("plugin.json", ".claude-plugin/plugin.json"))
        self.assertEqual((a["name"], a["version"]), (b["name"], b["version"]))

    @unittest.skipUnless(os.environ.get("SMUDGE_TEST_PLUGIN"), "fetches uv and Python when they are missing")
    def test_the_plugin_answers(self):
        at = Path(clients.__file__).parents[3] / "connectors/plugin" / ("start.cmd" if os.name == "nt" else "start")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            asks = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}, {"id": 2, "method": "tools/list", "params": {}}]
            r = subprocess.run([str(at)], input="".join(json.dumps({"jsonrpc": "2.0"} | x) + "\n" for x in asks), capture_output=True, encoding="utf-8", timeout=300, env=os.environ | {"SMUDGE_HOME": d})
            last = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else self.fail(r.stderr + "".join(f.read_text(encoding="utf-8", errors="replace") for f in Path(d).glob("tools/*.log")))
            self.assertIn("submit_answer", {t["name"] for t in last["result"]["tools"]})

    def test_file(self):
        code, data, head = self.send("GET", "/api/connect/claude-desktop/file")
        self.assertEqual((code, data[:2]), (200, b"PK"))
        self.assertIn(".mcpb", head["Content-Disposition"])
        self.assertEqual(self.send("GET", "/api/connect/codex/file")[0], 404)

    def test_chats_read_tick_save_undo(self):
        x = self.job(self.send("POST", "/api/connect/chats", packed({"conversations.json": CLAUDE}), **{"X-Filename": "my%20export.zip"})[1])["result"]
        self.assertEqual(self.send("GET", "/api/connect")[1]["chats"], [])
        self.assertEqual(self.send("POST", f"/api/connect/chats/{x['id']}/keep", {"ids": []})[0], 400)
        kept = self.job(self.send("POST", f"/api/connect/chats/{x['id']}/keep", {"ids": [x["chats"][0]["id"]]})[1])
        self.assertEqual(kept["result"], {"threads": 1, "notes": 0})
        self.assertEqual(self.send("GET", "/api/connect")[1]["chats"][0]["threads"], 1)
        self.assertEqual(self.send("DELETE", f"/api/connect/chats/{x['id']}")[0], 200)
        self.assertEqual(self.send("DELETE", f"/api/connect/chats/{x['id']}")[0], 404)
        bad = self.job(self.send("POST", "/api/connect/chats", b"hello")[1])
        self.assertTrue(bad["error"]["message"] and bad["error"]["fix"])

    def test_mcp_over_http_remembers_the_app(self):
        url = f"/mcp/{self.secrets['mcp_token']}"
        hello = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"clientInfo": {"name": "claude-ai"}, "capabilities": {"extensions": {mcp.UI: {}}}}}
        sid = self.send("POST", url, hello)[2]["Mcp-Session-Id"]
        tools = self.send("POST", url, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, **{"Mcp-Session-Id": sid})[1]["result"]["tools"]
        self.assertEqual(next(t for t in tools if t["name"] == "submit_answer")["_meta"]["ui"]["visibility"], ["app"])
        self.assertEqual(self.send("POST", url, {"jsonrpc": "2.0", "method": "notifications/initialized"})[0], 202)
        self.assertEqual(self.send("GET", url)[0], 405)
        self.assertEqual(self.send("POST", "/mcp/wrong", hello)[0], 401)


if __name__ == "__main__":
    unittest.main()
