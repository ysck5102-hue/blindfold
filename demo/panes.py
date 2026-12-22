#!/usr/bin/env python3
"""Right-hand panes of demo/record.sh.

host       runs the installed submit_api.py and prints each request
openshell  follows the sandbox's OpenShell log, network events only
"""
import os
import re
import subprocess
import sys
import time
from http.server import HTTPServer
from pathlib import Path

GREEN, RED, OFF = "\033[32m", "\033[31m", "\033[0m"


def host():
    sys.path.insert(0, str(Path.home() / "blindfold-host"))
    sys.dont_write_bytecode = True
    import submit_api
    send = submit_api.Handler._send

    def logged(handler, code, obj):
        color = GREEN if code == 200 else RED
        if obj.get("error") == "not aggregate-only":
            obj_note = "rejected by the report schema"
        else:
            obj_note = obj.get("error")
        note = obj_note or ("accepted" if obj.get("accepted") else "")
        print(f"{color}{code}{OFF} {handler.command} {handler.path}  {note}",
              flush=True)
        send(handler, code, obj)

    submit_api.Handler._send = logged
    print("listening; scores are never returned", flush=True)
    HTTPServer(("0.0.0.0", 18080), submit_api.Handler).serve_forever()


def openshell():
    name_file = Path(os.environ["DEMO_DIR"]) / "sandbox"
    while not name_file.exists():
        time.sleep(0.5)
    name = name_file.read_text().strip()
    print(f"sandbox {name}", flush=True)
    log = subprocess.Popen(
        ["openshell", "logs", name, "--tail", "--since", "5m"],
        stdout=subprocess.PIPE, text=True)
    for line in log.stdout:
        line = re.sub(r"\x1b\[[0-9;]*m", "", line)
        m = re.search(r"(HTTP|NET):\w+ \[\w+\] (ALLOWED|DENIED) (.*?)"
                      r"(?: \[policy:| \[|$)", line)
        # An allowed connection is followed by its HTTP line; skip the pair.
        if not m or (m[1], m[2]) == ("NET", "ALLOWED"):
            continue
        what = re.sub(r"http://host\.openshell\.internal:18080", "", m[3])
        what = re.sub(r"/\S*/(python[\d.]*|curl)\(\d+\)", r"\1", what)
        color = GREEN if m[2] == "ALLOWED" else RED
        print(f"{color}{m[2]}{OFF} {what.strip()}", flush=True)


if __name__ == "__main__":
    {"host": host, "openshell": openshell}[sys.argv[1]]()
