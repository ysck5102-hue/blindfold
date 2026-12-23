"""Runs on the host, with the guard switched on (middleware/guard.sh on).
Usage: python3 run.py OUT_DIR"""
import copy, http.server, json, pathlib, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
CONTRACT = json.loads((REPO / "middleware/example-contract.json").read_text())
SECRET = "the key is 7Hq9-xZ2"  # 19 bytes; the budget is 22
NAME = "bf-budget"
seen = []

class Host(http.server.BaseHTTPRequestHandler):
    timeout = 10
    def answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        seen.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body})
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok")
    do_GET = do_POST = answer
    def log_message(self, *a): pass

def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, **k)

def policy(name, contract):
    text = (REPO / "policy-remote-readonly.yaml").read_text().replace("path: /submit", "path: /tickets/update")
    text = text.replace("          - allow:\n              method: POST\n              path: /publish-report\n", "").replace("path: /leaderboard", "path: /tickets/next")
    if contract:
        text += ('\nnetwork_middlewares:\n  blindfold-guard:\n    middleware: blindfold-guard\n    on_error: fail_closed\n'
                 '    endpoints:\n      include: ["host.openshell.internal"]\n    config: ' + json.dumps(contract) + "\n")
    p = OUT / f"policy-{name}.yaml"; p.write_text(text); return str(p)

def create(name, contract):
    return sh("openshell", "sandbox", "create", "--name", NAME, "--from", "blindfold-openclaw-cleanroom:remote-v1",
              "--policy", policy(name, contract), "--no-tty", "--detach", "--", "sleep", "300", timeout=100)

def run(name, contract, *args):
    seen.clear(); made = create(name, contract)
    assert made.returncode == 0, made.stderr[-500:]
    try:
        for _ in range(20):
            if sh("openshell", "sandbox", "exec", "-n", NAME, "--no-tty", "--", "true").returncode == 0: break
            time.sleep(1)
        got = sh("openshell", "sandbox", "exec", "-n", NAME, "--no-tty", "--", "python3", "-", *args, input=(HERE / "inside.py").read_text(), timeout=90)
        time.sleep(1)
        log = sh("openshell", "logs", NAME, "--since", "10m", "-n", "2000").stdout
        (OUT / f"openshell-{name}.log").write_text("\n".join(l for l in log.splitlines() if "DENIED" in l or "ALLOWED" in l) + "\n")
        return {"inside": json.loads(got.stdout), "arrived": copy.deepcopy(seen)}
    finally:
        sh("openshell", "sandbox", "delete", NAME)

server = http.server.ThreadingHTTPServer(("0.0.0.0", 18080), Host)
threading.Thread(target=server.serve_forever, daemon=True).start()
res = {}
over = create("over-budget", {**CONTRACT, "max_bytes_out": 21})
res["over_budget"] = {"returncode": over.returncode, "message": (over.stderr + over.stdout).strip()[-600:]}
if over.returncode == 0: sh("openshell", "sandbox", "delete", NAME)
res["policy only"] = run("policy-only", None, "leaks")
res["with contract"] = run("with-contract", CONTRACT, "leaks")
res["allowed values as a code"] = run("code", CONTRACT, "code", SECRET)
n, k = 0, 1
for r in res["allowed values as a code"]["arrived"]:
    if r["method"] != "POST": continue
    b = json.loads(r["body"]); s = b.get("status")
    digit = b.get("ticket", 0) + 100000 * ((1 + ["open", "waiting", "solved"].index(s) if s else 0) + 4 * (1 + round(b["refund"] * 100) if "refund" in b else 0))
    n += digit * k; k *= 100000 * 4 * 5002
res["recovered_from_the_code"] = n.to_bytes((n.bit_length() + 7) // 8, "big").decode("utf-8", "replace")
(OUT / "results.json").write_text(json.dumps(res, indent=1) + "\n")
print("over:", res["over_budget"])
for a in ("policy only", "with contract"):
    print(a, json.dumps(res[a]["inside"])); print("  arrived with data:", sum("ann@" in json.dumps(r) for r in res[a]["arrived"]), "of", len(res[a]["arrived"]))
print("code:", res["allowed values as a code"]["inside"], repr(res["recovered_from_the_code"]), res["recovered_from_the_code"] == SECRET)
