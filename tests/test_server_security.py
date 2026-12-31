import argparse
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from smudge import brand
from smudge.cli import _address
from smudge.demo import seed_demo_store
from smudge.server import create_server
from smudge.store import Store


class TestServerSecurityAndApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name))
        seed_demo_store(self.store, exam_id="lsat")
        self.srv, self.secrets = create_server(self.store, port=0, allow_demo_switch=True)
        self.port = self.srv.server_address[1]
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def _req(self, method, path, headers=None, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        hdrs = dict(headers or {})
        raw = json.dumps(body).encode("utf-8") if body is not None else None
        if raw is not None:
            hdrs.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read().decode("utf-8")
        conn.close()
        return resp.status, data

    def test_other_hosts_and_origins_are_turned_away(self):
        here = f"127.0.0.1:{self.port}"
        for headers in ({"Host": f"attacker.evil:{self.port}"}, {"Host": here, "Origin": "https://attacker.evil"}, {"Host": here, "Origin": "null"},
                        {"Host": here, "Sec-Fetch-Site": "cross-site"}, {"Host": here, "Sec-Fetch-Site": "same-site"}):
            for method, path in (("GET", "/api/state"), ("POST", "/api/onboarding")):
                self.assertEqual(self._req(method, path, headers=headers)[0], 403, headers)
        self.assertEqual(self._req("GET", "/api/state", headers={"Host": here, "Origin": f"http://{here}", "Sec-Fetch-Site": "same-origin"})[0], 200)
        self.assertEqual(self._req("GET", "/", headers={"Host": here, "Sec-Fetch-Site": "cross-site"})[0], 200)      # a link may open the page

    def test_one_more_address_and_no_other(self):
        host, home = "my-mac.example.com:8450", "https://my-mac.example.com:8450"
        self.assertEqual(self._req("GET", "/", headers={"Host": host})[0], 403)          # only when the student named it
        self.srv.shutdown()
        self.srv.server_close()
        self.srv, self.secrets = create_server(self.store, port=0, allow_demo_switch=True, also=home)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        same = {"Host": host, "Origin": home, "Sec-Fetch-Site": "same-origin"}
        self.assertEqual(self._req("GET", "/api/state", headers=same)[0], 200)
        for wrong in ({"Host": "other.example.com:8450"}, {"Origin": "https://attacker.evil"}, {"Origin": home.replace("https", "http")}, {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self._req("GET", "/api/state", headers=same | wrong)[0], 403, wrong)
        self.assertEqual(self._req("GET", "/api/state", headers={"Host": f"127.0.0.1:{self.port}"})[0], 200)

    def test_the_extra_address_is_https_with_nothing_after_it(self):
        self.assertEqual(_address("https://My-Mac.example.com:8450/"), "https://my-mac.example.com:8450")
        for bad in ("http://my-mac.example.com", "my-mac.example.com", "https://", "https://a.example.com/x", "https://me@a.example.com"):
            with self.assertRaises(argparse.ArgumentTypeError):
                _address(bad)

    def test_mcp_needs_its_token(self):
        ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        self.assertEqual(self._req("POST", "/mcp/not-a-valid-token", body=ask)[0], 401)
        status, body = self._req("POST", f"/mcp/{self.secrets['mcp_token']}", body=ask)
        self.assertEqual(status, 200)
        self.assertIn("submit_answer", body)

    def test_pages_and_errors(self):
        status, html = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(brand.NAME, html)
        self.assertEqual(self._req("GET", "/set/abc")[1], html)                      # an app address
        self.assertEqual(self._req("GET", "/../store.py")[0], 404)
        self.assertEqual(self._req("GET", "/%2e%2e/store.py")[0], 404)
        self.assertEqual(self._req("GET", "/api/nope")[0], 404)
        self.assertEqual(self._req("DELETE", "/api/state")[0], 405)
        self.assertEqual(self._req("POST", "/api/onboarding", body=[1])[0], 400)

    def test_first_run_and_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.srv.app.store = Store(Path(tmp))
            state = json.loads(self._req("GET", "/api/state")[1])
            self.assertIsNone(state["profile"])
            bad = self._req("POST", "/api/onboarding", body={"exam": "gre", "stage": "starting", "test_date": "soon"})
            self.assertEqual((bad[0], "fix" in json.loads(bad[1])["error"]), (400, True))
            self.assertIsNone(json.loads(self._req("GET", "/api/state")[1])["profile"])
            s = json.loads(self._req("POST", "/api/onboarding", body={"exam": "gre", "stage": "starting", "test_date": None, "timezone": "America/Chicago"})[1])
            self.assertEqual((s["profile"]["exam"], s["profile"]["timezone"], s["days_left"], s["exam"]["id"]), ("gre", "America/Chicago", None, "gre"))
            s = json.loads(self._req("PATCH", "/api/settings", body={"theme": "dark", "test_date": "2099-01-01"})[1])
            self.assertEqual((s["settings"]["theme"], s["profile"]["test_date"]), ("dark", "2099-01-01"))
            self.assertGreater(s["days_left"], 1000)


if __name__ == "__main__":
    unittest.main()
