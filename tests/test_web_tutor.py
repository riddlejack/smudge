"""The tutor for the app on the web: who may call it, and work that goes to the page and back."""
import http.client
import json
import os
import tempfile
import threading
import unittest
from unittest import mock

from smudge import brand
from smudge.api.http import ApiError

SITE = "https://study.example"


class WebTutor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, {brand.HOME_ENV: self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        from smudge.chat import remote
        self.remote = remote
        remote.pair(SITE, "right")
        remote.pair("https://other.example", "theirs")
        self.srv = remote.make(0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def req(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, json.dumps(body) if body is not None else None, {k.replace("_", "-"): v for k, v in headers.items()})
        return c.getresponse()

    def test_only_the_site_with_its_own_code(self):
        ok = self.req("GET", "/api/page/hello", Origin=SITE, X_Tutor_Code="right")
        self.assertEqual((ok.status, ok.getheader("Access-Control-Allow-Origin")), (200, SITE))
        for h in ({}, {"Origin": SITE}, {"Origin": SITE, "X_Tutor_Code": "wrong"}, {"Origin": SITE, "X_Tutor_Code": "theirs"}, {"Origin": "https://evil.example", "X_Tutor_Code": "right"},
                  {"X_Tutor_Code": "right"}, {"Origin": SITE, "X_Tutor_Code": "right", "Host": "evil.example"}):
            with self.subTest(h):
                self.assertEqual(self.req("GET", "/api/page/hello", **h).status, 403)
        self.assertEqual(self.req("OPTIONS", "/api/chat/threads", Origin=SITE).status, 204)
        self.assertEqual(self.req("OPTIONS", "/api/chat/threads", Origin="https://evil.example").getheader("Access-Control-Allow-Origin"), None)

    def test_nothing_else_of_the_app_is_here(self):
        for path in ("/", "/api/state", "/api/mine"):
            self.assertEqual(self.req("GET", path, Origin=SITE, X_Tutor_Code="right").status, 404)

    def test_the_page_does_the_work(self):
        page = self.remote.Page()
        h = self.remote.PageHost.__new__(self.remote.PageHost)
        h.ask = lambda m, *a: page.ask("own", m, *a)
        with self.assertRaises(ApiError):
            h.locked()                                           # no page is open
        work = page.work()
        next(work)

        def answer():
            _, w = next(work)
            page.waiting[w["id"]][1].append({"value": ["Shown.", False]} if w["method"] == "call" else {"error": {"status": 409, "message": "No."}})
            page.waiting[w["id"]][0].set()
        t = threading.Thread(target=answer)
        t.start()
        self.assertEqual(h.call("progress", {}, {"id": "c1"}), ("Shown.", False))
        t.join()
        t = threading.Thread(target=answer)
        t.start()
        with self.assertRaises(ApiError):
            h.question("q")
        t.join()


if __name__ == "__main__":
    unittest.main()
