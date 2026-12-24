#!/usr/bin/env python3
"""How many write operations of real APIs take free text? Reads the
descriptions their owners publish on GitHub (JSON only), at a fixed commit,
and counts with ../../middleware/from_openapi.py. Keeps no copy of them.

    python3 evidence/2026-12-24-api-survey/survey.py > results.json

The list was fixed before the first count. An API that could not be read
stays in the result, with the reason.
"""
import concurrent.futures
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "middleware"))
import from_openapi  # noqa: E402

APIS = {
    "GitHub": ("github/rest-api-description", "main",
               "descriptions/api.github.com/api.github.com.json"),
    "Stripe": ("stripe/openapi", "master", "openapi/spec3.json"),
    "Slack": ("slackapi/slack-api-specs", "master",
              "web-api/slack_web_openapi_v2.json"),
    "Twilio": ("twilio/twilio-oai", "main",
               "spec/json/twilio_api_v2010.json"),
    "Discord": ("discord/discord-api-spec", "main", "specs/openapi.json"),
    "Square": ("square/connect-api-specification", "master", "api.json"),
    "Box": ("box/box-openapi", "main", "openapi.json"),
    "PagerDuty": ("PagerDuty/api-schema", "main",
                  "reference/REST/openapiv3.json")}


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "survey"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return answer.read()


def one(name):
    repo, branch, path = APIS[name]
    try:
        commit = json.loads(fetch(f"https://api.github.com/repos/{repo}"
                                  f"/commits/{branch}"))["sha"]
        data = fetch(f"https://raw.githubusercontent.com/{repo}/{commit}"
                     f"/{path}")
        return {"api": name, "file": f"{repo}/{path}", "commit": commit,
                "sha256": hashlib.sha256(data).hexdigest(),
                **from_openapi.count(json.loads(data))}
    except Exception as problem:  # recorded, not hidden
        return {"api": name, "file": f"{repo}/{path}",
                "not_read": f"{type(problem).__name__}: {problem}"}


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        results = list(pool.map(one, APIS))
    print(json.dumps(results, indent=1))
    for r in results:
        print(r["api"], {k: r.get(k) for k in ("writes", "with_body",
              "free_text", "notes", "not_read")}, file=sys.stderr)
