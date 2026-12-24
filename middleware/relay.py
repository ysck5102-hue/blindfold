#!/usr/bin/env python3
"""The last step before the API: sends a new request in place of the agent's.

OpenShell does not show a middleware every header. Credential, routing and
connection headers are left out (we found ten: Authorization, Cookie,
Proxy-Authorization, Proxy-Connection, Keep-Alive, TE, Trailer,
X-Amz-Security-Token, X-Amz-Date, X-Amz-Content-Sha256), and a middleware
cannot remove them. Whatever an agent writes there passes guard.py unseen
and reaches the host. So let the sandbox reach this relay instead of the API:

    python3 middleware/relay.py contract.json --to http://127.0.0.1:18081

It takes the method, the path and the body, checks them against the same
contract, and drops everything else. The API gets the same few headers every
time. If the API needs a key, the relay adds it, so the key is never in the
sandbox, nor in OpenShell:

    RELAY_KEY="Bearer ..." python3 middleware/relay.py contract.json \\
        --to https://api.example.com --key-header Authorization

It does not replace the guard, which counts requests per sandbox and
keeps a sandbox that is over budget from starting. Standard library only.
"""
import argparse
import http.client
import http.server
import json
import os
import sys
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract  # noqa: E402


def handler(rules, upstream, key=None):
    """A relay for the routes of `rules` (a Contract) to `upstream`. `key`
    is a header the relay adds itself: {"Authorization": "Bearer ..."}."""
    to = urlsplit(upstream)
    connect = {"http": http.client.HTTPConnection,
               "https": http.client.HTTPSConnection}[to.scheme]

    class Relay(http.server.BaseHTTPRequestHandler):
        timeout = 10

        def answer(self):
            self.close_connection = True
            try:
                body = self.checked_body()
            except contract.Refused as code:
                return self.reply(403, json.dumps({"error": str(code)})
                                  .encode() + b"\n")
            up = connect(to.hostname, to.port, timeout=30)
            try:
                up.request(self.command, self.path, body or None,
                           {"Accept": "*/*", "User-Agent": "blindfold-relay",
                            **({"Content-Type": "application/json"}
                               if body else {}), **(key or {})})
                got = up.getresponse()
                self.reply(got.status, got.read())
            except (OSError, http.client.HTTPException):
                self.reply(502, b'{"error": "api_not_reachable"}\n')
            finally:
                up.close()

        do_GET = do_POST = do_PUT = do_PATCH = answer

        def checked_body(self):
            """The body to send on, rebuilt from the contract, or Refused."""
            route = self.command, self.path
            if route not in rules.routes:
                raise contract.Refused("route_not_allowed")
            size = self.headers.get("Content-Length", "0")
            if ("Transfer-Encoding" in self.headers or not size.isdigit()
                    or int(size) > contract.MAX_BODY):
                raise contract.Refused("body_not_allowed")
            body = self.rfile.read(int(size))
            if rules.routes[route][1] is not None:
                return rules.rebuild(route, body)
            if body:
                raise contract.Refused("body_not_allowed")
            return b""

        def reply(self, status, data):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    return Relay


def make_server(address, *args):
    return http.server.ThreadingHTTPServer(address, handler(*args))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("contract")
    parser.add_argument("--to", required=True, help="address of the API")
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--key-header", help="header for the API's key; the"
                        " value comes from the variable RELAY_KEY")
    args = parser.parse_args()
    with open(args.contract, encoding="utf-8") as f:
        rules = contract.Contract(json.load(f))
    key = {args.key_header: os.environ["RELAY_KEY"]} if args.key_header else None
    print(f"relay on port {args.port} for {args.to}", flush=True)
    make_server((args.bind, args.port), rules, args.to, key).serve_forever()
