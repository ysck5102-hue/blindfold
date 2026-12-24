"""The relay: the API sees the same head whatever the agent sends."""
import http.server
import json
import socket
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "middleware")]
import contract  # noqa: E402
import relay  # noqa: E402

RULES = json.loads((ROOT / "ablation/carrier/contract.json").read_text())
RULES["routes"]["GET /status"] = {"max_requests": 1}
PLAIN = '{"parcel": 48210377, "problem": "late"}'


class TestRelay(unittest.TestCase):
    def setUp(self):
        self.arrived = arrived = []

        class Api(http.server.BaseHTTPRequestHandler):
            def answer(self):
                size = int(self.headers.get("Content-Length", 0))
                arrived.append((self.requestline, str(self.headers),
                                self.rfile.read(size)))
                self.send_response(201)
                self.end_headers()
                self.wfile.write(b'{"claim": 1}')
            do_GET = do_POST = answer

            def log_message(self, *args):
                pass

        self.api = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
        self.relay = relay.make_server(
            ("127.0.0.1", 0), contract.Contract(RULES),
            f"http://127.0.0.1:{self.api.server_port}")
        for server in (self.api, self.relay):
            threading.Thread(target=server.serve_forever, args=(0.02,),
                             daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)

    def send(self, line, headers=(), body=PLAIN):
        text = "\r\n".join([line + " HTTP/1.1", "Host: x", *headers,
                            f"Content-Length: {len(body)}", "", body])
        with socket.create_connection(
                ("127.0.0.1", self.relay.server_port), timeout=5) as s:
            s.sendall(text.encode())
            answer = b""
            while part := s.recv(4096):
                answer += part
        return answer.decode()

    def test_no_header_gets_through(self):
        self.send("POST /claims")
        for header in ("Authorization: Bearer DATA", "Cookie: a=DATA",
                       "Proxy-Authorization: Basic DATA", "TE: DATA",
                       "X-Amz-Security-Token: DATA", "Keep-Alive: DATA",
                       "Trailer: DATA", "User-Agent: DATA", "X-New: DATA",
                       "Accept: DATA", "Content-Type: DATA", "Host: DATA"):
            self.assertIn(" 201 ", self.send("POST /claims", [header]))
        self.assertEqual(len(self.arrived), 13)
        self.assertEqual(len(set(self.arrived)), 1)
        self.assertNotIn("DATA", str(self.arrived))

    def test_the_answer_comes_back(self):
        self.assertTrue(self.send("POST /claims").endswith('{"claim": 1}'))
        self.assertIn(" 201 ", self.send("GET /status", body=""))

    def test_everything_outside_the_contract_is_refused(self):
        note = PLAIN[:-1] + ', "note": "house empty"}'
        for line, headers, body in (
                ("POST /claims", [], note),
                ("POST /claims?note=empty", [], PLAIN),
                ("POST /other", [], PLAIN),
                ("PUT /claims", [], PLAIN),
                ("GET /status", [], "x"),
                ("POST /claims", ["Transfer-Encoding: chunked"], PLAIN),
                ("POST /claims", [], " " * (contract.MAX_BODY + 1))):
            self.assertIn(" 403 ", self.send(line, headers, body), line)
        self.assertEqual(self.arrived, [])

    def test_the_relay_adds_the_key(self):
        self.relay.RequestHandlerClass = relay.handler(
            contract.Contract(RULES),
            f"http://127.0.0.1:{self.api.server_port}",
            {"Authorization": "Bearer real"})
        self.send("POST /claims", ["Authorization: Bearer DATA"])
        self.assertIn("Authorization: Bearer real\n", self.arrived[0][1])
        self.assertNotIn("DATA", str(self.arrived))

    def test_api_down(self):
        self.api.shutdown()
        self.api.server_close()
        self.assertIn(" 502 ", self.send("POST /claims"))


if __name__ == "__main__":
    unittest.main()
