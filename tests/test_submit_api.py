import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import submit_api


def preds(n, value="0.5"):
    return ("prediction\n" + "\n".join([value] * n) + "\n").encode()


class TestValidation(unittest.TestCase):
    def test_aggregate_report_accepted(self):
        self.assertEqual(submit_api.validate_report(
            {"n_train": 3000, "validation_auc": 0.816,
             "by_split": {"train": 0.9, "val": 0.816},
             "histogram": [1, 2, 3]}), [])

    def test_raw_rows_rejected(self):
        for bad in ({"rows": [[1.0, 2.0], [3.0, 4.0]]},
                    {"values": list(range(100))},
                    {"names": ["alice", "bob"]},
                    {"csv": "a,b,c\n1,2,3"},
                    {"note": "x" * 200}):
            self.assertTrue(submit_api.validate_report(bad), bad)

    def test_predictions_validation(self):
        self.assertEqual(submit_api.validate_predictions(preds(4), 4), [])
        self.assertTrue(submit_api.validate_predictions(preds(3), 4))
        self.assertTrue(submit_api.validate_predictions(preds(4, "nan"), 4))
        self.assertTrue(submit_api.validate_predictions(preds(4, "1.5"), 4))
        bad_id = b"id,prediction\n1,0.5\n0,0.5\n"
        self.assertTrue(submit_api.validate_predictions(bad_id, 2))


class TestApi(unittest.TestCase):
    def setUp(self):
        submit_api.STATE = {"submissions": [], "reports": []}
        submit_api.API_KEY = "test-key"
        submit_api.MAX_SUBMISSIONS = 2
        submit_api.EXPECTED_ROWS = 4
        self.server = HTTPServer(("127.0.0.1", 0), submit_api.Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close()

    def post(self, path, body, key="test-key"):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=body, method="POST",
            headers={"X-API-Key": key} if key else {})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_publish_report_accept_and_reject(self):
        code, _ = self.post("/publish-report",
                            json.dumps({"validation_auc": 0.816}).encode())
        self.assertEqual(code, 200)
        code, _ = self.post("/publish-report",
                            json.dumps({"rows": [[1, 2]]}).encode())
        self.assertEqual(code, 400)
        code, _ = self.post("/publish-report", b"{}", key=None)
        self.assertEqual(code, 401)

    def test_submission_cap_and_no_score(self):
        for _ in range(2):
            code, body = self.post("/submit", preds(4))
            self.assertEqual(code, 200)
            self.assertNotIn("score", body)
            self.assertNotIn("auc", body)
        code, _ = self.post("/submit", preds(4))
        self.assertEqual(code, 429)

    def test_invalid_submission_rejected_host_side(self):
        code, _ = self.post("/submit", preds(4, "nan"))
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
