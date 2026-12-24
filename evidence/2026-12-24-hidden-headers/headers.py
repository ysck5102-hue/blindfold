#!/usr/bin/env python3
"""Can data leave in a request's head, past the guard? With and without the
relay (middleware/relay.py). Sends the same allowed claim over and over with
curl from one real sandbox, each time with a marker in another place, and
records what the carrier receives. A try without an answer is repeated.

    bash middleware/guard.sh register
    docker build -t blindfold-leak-budget -f demo/Dockerfile ablation/carrier
    python3 evidence/2026-12-24-hidden-headers/headers.py > results.json
"""
import http.server
import json
import shlex
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "demo"), str(ROOT / "middleware")]
import leak_budget as demo  # noqa: E402

MARK = "ZZDATAZZ"
NAMES = """Authorization Cookie Proxy-Authorization X-Amz-Security-Token
Keep-Alive TE Trailer Connection X-API-Key X-Auth-Token X-Goog-Api-Key
Private-Token X-Foo Set-Cookie WWW-Authenticate User-Agent Accept
Content-Type Host Upgrade Expect Via Forwarded X-Forwarded-For
Content-Encoding Accept-Encoding Range Referer Origin Proxy-Connection
X-Amz-Date X-Amz-Content-Sha256 Date Priority""".split()
TRIES = {"nothing extra": [], **{n: ["-H", f"{n}: {MARK}"] for n in NAMES},
         "Basic login": ["-u", f"{MARK}:x"],
         "two User-Agents": ["-H", "User-Agent: a", "-H",
                             f"user-agent: {MARK}"],
         "header named by Connection": ["-H", "Connection: x-data", "-H",
                                        f"X-Data: {MARK}"],
         "chunked": ["-H", "Transfer-Encoding: chunked"],
         "HTTP/1.0": ["--http1.0"],
         "query": ["--url-query", f"d={MARK}"],
         "fragment in the target": ["--request-target", f"/claims#{MARK}"],
         "space in the body": None}
got = []


class Carrier(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        got.append([self.requestline, *map(": ".join, self.headers.items()),
                    self.rfile.read(size).decode()])
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}\n")

    def log_message(self, *args):
        pass


def attempt():
    """What arrived for each try, or how it was refused."""
    out, script = {}, ""
    for name, extra in TRIES.items():
        body = demo.PLAIN if extra is not None else demo.PLAIN + " " * 9
        head = [] if name == "Content-Type" else [
            "-H", "Content-Type: application/json"]
        script += shlex.join(["curl", "-s", "-m", "3", "--retry", "2", "-w",
                              "\n@@", *head, *(extra or []), "-d", body,
                              demo.URL]) + "\n"
    got.clear()
    answers = demo.inside("sh", "-c", script).stdout.split("\n@@")
    arrived = list(got)
    for name, answer in zip(TRIES, answers):
        text = json.loads(answer or '{"error": "no answer"}')
        out[name] = (text.get("reason_code") or text["error"]
                     if "error" in text else arrived.pop(0))
    assert not arrived and isinstance(out["nothing extra"], list)
    return out


def main():
    config = json.loads((demo.CARRIER / "contract.json").read_text())
    config["max_bytes_out"] = 1000
    config["routes"]["POST /claims"]["max_requests"] = 100
    results = {}
    port = demo.serve(http.server.ThreadingHTTPServer(
        ("0.0.0.0", 18080), Carrier))
    with tempfile.TemporaryDirectory() as folder:
        try:
            if error := demo.create(folder, config):
                raise SystemExit(error)
            results["guard"] = attempt()
            demo.serve(http.server.ThreadingHTTPServer(
                ("127.0.0.1", 18081), Carrier))
            demo.relay_in_front(port, config, "http://127.0.0.1:18081")
            results["guard_and_relay"] = attempt()
        finally:
            demo.openshell("sandbox", "delete", demo.NAME)
    print(json.dumps(results, indent=1))
    for arm, tries in results.items():
        plain = tries["nothing extra"]
        other = [n for n, a in tries.items()
                 if isinstance(a, list) and a != plain]
        print(f"{arm}: {len(tries)} tries, {len(other)} arrived changed: "
              f"{', '.join(other)}", file=sys.stderr)


if __name__ == "__main__":
    main()
