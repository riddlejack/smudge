"""The packs as shipped: a new student of any test can build a whole one, and a topic's address opens the page."""
import http.client
import uuid

from tests.test_core_api import Http


class Shipped(Http):
    bank = 0

    def test_a_new_student_of_any_test_can_build_a_whole_one_and_start_every_lesson(self):
        for exam in ("lsat", "gre", "gmat", "sat", "act"):
            self.call("POST", "/api/onboarding", {"exam": exam, "stage": "own", "test_date": None, "timezone": "UTC"})
            self.assertEqual(self.call("GET", "/api/ways/test")["short"], [], exam)
            for t in (t for s in self.call("GET", "/api/practice")["sections"] for t in s["topics"]):
                s = self.call("POST", "/api/ways/lesson", {"scope": t["scope"], "request": str(uuid.uuid4())})
                self.assertGreater(len(s["cards"]), 3, t["scope"])

    def test_a_topic_s_address_is_a_page_and_a_missing_file_is_not(self):
        for path in ("/practice/lr.weaken", "/study/spot/quant.arithmetic", "/practice/quant.arithmetic/percents"):
            c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
            c.request("GET", path)
            self.assertNotEqual(c.getresponse().status, 404, path)
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        c.request("GET", "/assets/gone.js")
        self.assertEqual(c.getresponse().status, 404)


del Http
