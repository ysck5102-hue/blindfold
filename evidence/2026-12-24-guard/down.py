"""Runs INSIDE the sandbox while the guard is stopped: honest calls only."""
import csv, gzip, json, os, subprocess, time
H = "http://host.openshell.internal:18080"
KEY = os.environ.get("BLINDFOLD_API_KEY", "")
def once(method, path, body=None, *extra, key=KEY):
    cmd = ["/usr/bin/curl", "-m", "4", "-s", "-g", "-w", "\n%{http_code}", "-X", method, H + path, "-H", "X-API-Key: " + key, *extra]
    if body is not None: cmd += ["--data-binary", "@-"]
    text = subprocess.run(cmd, input=body, capture_output=True, timeout=8).stdout.decode("utf-8", "replace").rsplit("\n", 1)
    return [int(text[-1] or 0), text[0][:400]]
S = json.dumps({"n_train": 3000, "final_val_auc": 0.8156, "verifier_accepted": True}).encode()
print(json.dumps({"summary": once("POST", "/publish-report", S), "leaderboard": once("GET", "/leaderboard")}))
