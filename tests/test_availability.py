"""A stalled client must not block the host API, and parallel requests
must not get past the caps."""
import json
import socket
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import submit_api


class TestAvailability(unittest.TestCase):
    def setUp(self):
        for name, value in {"STATE": {"submissions": [], "reports": []},
                            "API_KEY": "", "MAX_SUBMISSIONS": 5,
                            "EXPECTED_ROWS": 4}.items():
            patcher = mock.patch.object(submit_api, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.server = submit_api.Server(("127.0.0.1", 0), submit_api.Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def connect(self, data=b""):
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        self.addCleanup(sock.close)
        sock.sendall(data)
        return sock

    def leaderboard(self):
        url = f"http://127.0.0.1:{self.port}/leaderboard"
        with urllib.request.urlopen(url, timeout=3) as r:
            return json.loads(r.read())

    def post(self, path, body):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=body, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code

    def test_stalled_clients_do_not_block_others(self):
        self.connect()
        self.connect(b"POST /submit HTTP/1.1\r\nHost: x\r\n"
                     b"Content-Length: 100\r\n\r\nabc")
        time.sleep(0.1)
        self.assertEqual(self.leaderboard(), {"submissions": 0})

    def test_silent_connection_is_closed(self):
        with mock.patch.object(submit_api.Handler, "timeout", 0.2):
            sock = self.connect(b"POST /submit HTTP/1.1\r\nHost: x\r\n"
                                b"Content-Length: 100\r\n\r\nabc")
            self.assertEqual(sock.recv(100), b"")

    def test_caps_hold_for_parallel_requests(self):
        body = b"prediction\n" + b"0.5\n" * 4
        with ThreadPoolExecutor(20) as pool:
            subs = list(pool.map(lambda _: self.post("/submit", body),
                                 range(20)))
            reps = list(pool.map(
                lambda _: self.post("/publish-report", b'{"n_train": 1}'),
                range(20)))
        self.assertEqual(subs.count(200), submit_api.MAX_SUBMISSIONS)
        self.assertEqual(reps.count(200), submit_api.MAX_REPORTS)

    def test_negative_zero_is_not_a_spare_symbol(self):
        stored = submit_api.canonical_report({"final_val_auc": -0.0})
        self.assertEqual(json.dumps(stored), '{"final_val_auc": 0.0}')


if __name__ == "__main__":
    unittest.main()
