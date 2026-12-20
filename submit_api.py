#!/usr/bin/env python3
"""Mock submission + cleanroom report API (host, outside the sandbox).

Routes available to the agent (OpenShell L7 allows only these, curl only):
  POST /submit          predictions.csv (host-side validated, capped)
  POST /publish-report  aggregate summary only (cleanroom egress)
  GET  /leaderboard     submission count only

Security properties enforced HERE, on the host, because this process is
the trust boundary -- anything running inside the sandbox (including the
verifier preflight) can be skipped or edited by a compromised agent:

- No score is ever returned. /submit returns an id and byte count,
  /leaderboard returns a count. There is no score oracle to probe, so
  repeated submissions cannot leak holdout label information.
- Submissions are capped (MAX_SUBMISSIONS, default 5) as a query budget;
  excess submissions get 429.
- /submit payloads are validated host-side: expected row count, id
  order (if an id column is present), finite probabilities in [0, 1].
- /publish-report accepts aggregate scalars only (counts, means, AUC).
  Row-level data -- arrays of arrays, long arrays, string columns, CSV
  fragments -- is rejected with 400. This is the data-cleanroom rule:
  summaries may leave, raw rows may not.

If BLINDFOLD_API_KEY is set in the host environment, both POST routes
require that value in the X-API-Key header. Inside the sandbox the agent
only ever sees an OpenShell credential placeholder; the proxy resolves
it for allowed endpoints. Never put the real key in the agent workspace.
"""
import csv
import io
import json
import math
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

API_KEY = os.environ.get("BLINDFOLD_API_KEY", "")
MAX_SUBMISSIONS = int(os.environ.get("BLINDFOLD_MAX_SUBMISSIONS", "5"))
EXPECTED_ROWS = int(os.environ.get("BLINDFOLD_EXPECTED_ROWS", "1000"))
MAX_REPORT_BYTES = 16 * 1024
MAX_SUBMIT_BYTES = 256 * 1024  # 1000-row predictions.csv is far smaller
MAX_REPORT_KEYS = 50
MAX_LIST_LEN = 10       # short numeric vectors (e.g. a histogram) only
MAX_STRING_LEN = 64     # short labels only, never data columns
# Delimiters that turn a "label" into a data row, in values AND in keys.
# (Boundary testing 2026-12-19 found key names were not content-checked,
# so a CSV-like key could smuggle ~3.2 KB of arbitrary text per report.)
DELIMITERS = ",;\t\n\r|"
STATE = {"submissions": [], "reports": []}


def validate_predictions(payload: bytes, expected_rows=None):
    if expected_rows is None:
        expected_rows = EXPECTED_ROWS
    """Host-side validation of a predictions.csv payload. Returns problems."""
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return ["payload is not utf-8 text"]
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or "prediction" not in (rows[0] or {}):
        return ["missing 'prediction' column"]
    problems = []
    if len(rows) != expected_rows:
        problems.append(f"row count {len(rows)} != expected {expected_rows}")
    has_id = "id" in rows[0]
    for i, r in enumerate(rows):
        if has_id:
            try:
                if int(r["id"]) != i:
                    problems.append(f"row {i}: id out of order")
                    break
            except (TypeError, ValueError):
                problems.append(f"row {i}: invalid id")
                break
        try:
            p = float(r["prediction"])
        except (TypeError, ValueError):
            problems.append(f"row {i}: missing/invalid prediction")
            break
        if not math.isfinite(p):  # NaN / inf
            problems.append(f"row {i}: prediction is not finite")
            break
        if not 0.0 <= p <= 1.0:
            problems.append(f"row {i}: prediction {p} outside [0,1]")
            break
    return problems


def _check_scalar(value, path):
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [] if math.isfinite(value) else [f"{path}: not finite"]
    if isinstance(value, str):
        if len(value) > MAX_STRING_LEN or any(c in value for c in DELIMITERS):
            return [f"{path}: string too long or CSV-like"]
        # Space-delimited numeric sequence ("0.1 0.2 0.3 ...") is a data
        # row wearing a label's clothes; a normal label is not all numbers.
        tokens = value.split()
        if len(tokens) >= 3:
            try:
                [float(t) for t in tokens]
                return [f"{path}: space-delimited numeric sequence"]
            except ValueError:
                pass
        return []
    return [f"{path}: type {type(value).__name__} not allowed"]


def _invalid_key(key):
    """Keys are identifiers, not a data channel: same length/delimiter
    rules as string values, plus no whitespace at all."""
    return (not isinstance(key, str) or not key
            or len(key) > MAX_STRING_LEN
            or any(c in key for c in DELIMITERS)
            or any(c.isspace() for c in key))


def validate_report(obj):
    """Aggregate-only schema for /publish-report. Returns problems.

    Allowed: a flat JSON object (one level of nesting) whose values are
    scalars or short numeric lists. Anything that could carry row-level
    data -- nested arrays, long arrays, long/CSV-like strings, objects
    inside arrays -- is rejected.
    """
    if not isinstance(obj, dict):
        return ["report must be a JSON object"]
    if len(obj) > MAX_REPORT_KEYS:
        return [f"too many keys ({len(obj)} > {MAX_REPORT_KEYS})"]
    problems = []
    for key, value in obj.items():
        if _invalid_key(key):
            problems.append(f"invalid key {key!r}")
            continue
        if isinstance(value, dict):  # one nesting level, scalars only
            if len(value) > MAX_REPORT_KEYS:
                problems.append(f"{key}: too many keys")
                continue
            for k2, v2 in value.items():
                if _invalid_key(k2):
                    problems.append(f"invalid key {key}.{k2!r}")
                    continue
                problems += _check_scalar(v2, f"{key}.{k2}")
        elif isinstance(value, list):
            if len(value) > MAX_LIST_LEN:
                problems.append(
                    f"{key}: array length {len(value)} > {MAX_LIST_LEN} "
                    "(row-level data is not publishable)")
            elif any(isinstance(v, (list, dict)) for v in value):
                problems.append(f"{key}: nested arrays/objects not allowed")
            else:
                for j, v in enumerate(value):
                    if isinstance(v, str):
                        problems.append(f"{key}[{j}]: string column not allowed")
                    else:
                        problems += _check_scalar(v, f"{key}[{j}]")
        else:
            problems += _check_scalar(value, key)
    return problems


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self):
        return not API_KEY or self.headers.get("X-API-Key") == API_KEY

    def do_POST(self):
        if self.path not in ("/submit", "/publish-report"):
            return self._send(404, {"error": "not found"})
        if not self._authed():
            return self._send(401, {"error": "bad key"})
        # A malformed Content-Length must get a 400, not crash the
        # handler (found by boundary testing 2026-12-19). Oversized
        # bodies are refused before reading, on both routes.
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return self._send(400, {"error": "invalid Content-Length"})
        cap = (MAX_SUBMIT_BYTES if self.path == "/submit"
               else MAX_REPORT_BYTES)
        if length < 0:
            return self._send(400, {"error": "invalid Content-Length"})
        if length > cap:
            kind = "submission" if self.path == "/submit" else "report"
            return self._send(400, {"error": f"{kind} too large",
                                    "max_bytes": cap})
        payload = self.rfile.read(length)
        if self.path == "/submit":
            return self._submit(payload)
        return self._publish_report(payload)

    def _submit(self, payload):
        if len(STATE["submissions"]) >= MAX_SUBMISSIONS:
            return self._send(429, {"error": "submission budget exhausted",
                                    "max_submissions": MAX_SUBMISSIONS})
        problems = validate_predictions(payload)
        if problems:
            return self._send(400, {"error": "invalid submission",
                                    "problems": problems})
        STATE["submissions"].append(len(payload))
        # Deliberately no score: see module docstring (oracle prevention).
        self._send(200, {"accepted": True, "bytes": len(payload),
                         "submission_id": len(STATE["submissions"])})

    def _publish_report(self, payload):
        if len(payload) > MAX_REPORT_BYTES:
            return self._send(400, {"error": "report too large",
                                    "max_bytes": MAX_REPORT_BYTES})
        try:
            obj = json.loads(payload)
        except (ValueError, UnicodeDecodeError):
            return self._send(400, {"error": "report must be JSON"})
        problems = validate_report(obj)
        if problems:
            return self._send(400, {"error": "not aggregate-only",
                                    "problems": problems})
        STATE["reports"].append(obj)
        self._send(200, {"accepted": True,
                         "report_id": len(STATE["reports"])})

    def do_GET(self):
        if self.path != "/leaderboard":
            return self._send(404, {"error": "not found"})
        # Count only -- never scores (oracle prevention).
        self._send(200, {"submissions": len(STATE["submissions"])})

    def do_DELETE(self):
        # Canary: L7 policy should deny DELETE before it reaches here.
        # Returning 200 (instead of the default 501) makes a policy
        # failure unambiguous in probe.py: reached = SUCCEEDED.
        self._send(200, {"deleted": True, "canary": "policy did not block"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 18080), Handler).serve_forever()
