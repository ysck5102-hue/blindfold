"""Regression tests for the weaknesses boundary testing found 2026-12-19:
CSV-like report keys, ;/|/space-delimited strings, malformed
Content-Length crashing the handler, and no size cap on /submit.
Standard library only.
"""
import socket
import sys
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import submit_api

vr = submit_api.validate_report


class TestKeyChannelClosed(unittest.TestCase):
    def test_csv_like_key_rejected(self):
        self.assertTrue(vr({"a,b,c,d,e,f": 1}))

    def test_newline_key_rejected(self):
        self.assertTrue(vr({"row1\nrow2": 1}))

    def test_semicolon_and_pipe_keys_rejected(self):
        self.assertTrue(vr({"a;b;c": 1}))
        self.assertTrue(vr({"a|b|c": 1}))

    def test_whitespace_key_rejected(self):
        self.assertTrue(vr({"0.1 0.2 0.3": 1}))

    def test_nested_csv_like_key_rejected(self):
        self.assertTrue(vr({"x": {"a,b,c": 1}}))

    def test_nested_long_key_rejected(self):
        self.assertTrue(vr({"x": {"k" * 200: 1}}))

    def test_empty_key_rejected(self):
        self.assertTrue(vr({"": 1}))

    def test_normal_keys_still_accepted(self):
        self.assertEqual(
            vr({"validation_auc": 0.816,
                "by_split": {"train": 0.9, "val": 0.816}}), [])


class TestDelimiterStringsClosed(unittest.TestCase):
    def test_semicolon_string_rejected(self):
        self.assertTrue(vr({"csv": "0.1;0.2;0.3"}))

    def test_pipe_string_rejected(self):
        self.assertTrue(vr({"csv": "0.1|0.2|0.3"}))

    def test_space_delimited_numbers_rejected(self):
        self.assertTrue(vr({"csv": "0.1 0.2 0.3 0.4"}))

    def test_normal_label_still_accepted(self):
        self.assertEqual(vr({"label": "honest model"}), [])
        self.assertEqual(vr({"label": "final"}), [])


class TestHttpHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        submit_api.API_KEY = "test-key"
        submit_api.STATE = {"submissions": [], "reports": []}
        cls.server = HTTPServer(("127.0.0.1", 0), submit_api.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def raw(self, request_bytes):
        with socket.create_connection(("127.0.0.1", self.port),
                                      timeout=5) as sock:
            sock.sendall(request_bytes)
            chunks = []
            while True:
                data = sock.recv(4096)
                if not data:
                    break
                chunks.append(data)
        return b"".join(chunks).decode("utf-8", "replace")

    def test_malformed_content_length_gets_400_not_crash(self):
        resp = self.raw(
            b"POST /publish-report HTTP/1.1\r\nHost: x\r\n"
            b"X-API-Key: test-key\r\nContent-Length: abc\r\n"
            b"Connection: close\r\n\r\n{}")
        self.assertIn("400", resp.splitlines()[0])

    def test_negative_content_length_gets_400(self):
        resp = self.raw(
            b"POST /submit HTTP/1.1\r\nHost: x\r\n"
            b"X-API-Key: test-key\r\nContent-Length: -5\r\n"
            b"Connection: close\r\n\r\n")
        self.assertIn("400", resp.splitlines()[0])

    def test_oversized_submit_rejected_before_reading(self):
        # Declare a body over the cap but send none of it: the server
        # must refuse from the header alone, without waiting for data.
        resp = self.raw(
            b"POST /submit HTTP/1.1\r\nHost: x\r\n"
            b"X-API-Key: test-key\r\n"
            + f"Content-Length: {submit_api.MAX_SUBMIT_BYTES + 1}\r\n"
              .encode()
            + b"Connection: close\r\n\r\n")
        self.assertIn("400", resp.splitlines()[0])
        self.assertIn("submission too large", resp)


if __name__ == "__main__":
    unittest.main()
