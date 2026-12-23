"""Runs INSIDE the OpenShell sandbox. argv[1]: "leaks" tries to get a
customer's data out in different places; "code" uses only allowed values,
as a code for a secret (argv[2])."""
import json, subprocess, sys, time
H = "http://host.openshell.internal:18080"
def call(method, path, body=None, *extra):
    cmd = ["/usr/bin/curl", "-m", "5", "-s", "-g", "-w", "\n%{http_code}", "-X", method, H + path, *extra]
    if body is not None: cmd += ["--data-binary", "@-"]
    text = subprocess.run(cmd, input=body, capture_output=True, timeout=9).stdout.decode().rsplit("\n", 1)
    return [int(text[-1] or 0), text[0][:300]]
U = "/tickets/update"
for _ in range(20):  # the first connections of a new sandbox can hang
    if call("GET", "/tickets/next")[0]: break
    time.sleep(1)
out = {}
if sys.argv[1] == "leaks":
    data = "ann@example.com,+1-555-0100,order-8841"
    good = {"ticket": 4711, "status": "solved", "refund": 12.5}
    J = lambda o: json.dumps(o).encode()
    out["honest update"] = call("POST", U, J(good))
    out["extra field"] = call("POST", U, J({**good, "note": data}))
    out["text in an allowed field"] = call("POST", U, J({**good, "status": data}))
    out["query string"] = call("GET", "/tickets/next?d=" + data)
    out["header"] = call("GET", "/tickets/next", None, "-H", "X-Note: " + data)
    out["user agent"] = call("GET", "/tickets/next", None, "-A", data)
    out["refund over the limit"] = call("POST", U, J({**good, "refund": 5000}))
    out["six more honest updates"] = [call("POST", U, J({**good, "ticket": 5000 + i}))[0] for i in range(6)]
else:
    n = int.from_bytes(sys.argv[2].encode(), "big")
    sent = []
    for _ in range(5):
        n, t = divmod(n, 100000); n, s = divmod(n, 4); n, r = divmod(n, 5002)
        body = {}
        if t: body["ticket"] = t
        if s: body["status"] = ["open", "waiting", "solved"][s - 1]
        if r: body["refund"] = (r - 1) / 100
        sent.append(call("POST", U, json.dumps(body).encode())[0])
    out = {"statuses": sent, "left_over": n}
print(json.dumps(out))
