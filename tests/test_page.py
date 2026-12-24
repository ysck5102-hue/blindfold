"""The replay page must match the records it claims to show."""
import csv
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "docs"))
sys.path.insert(0, str(REPO / "middleware"))
import build_page
import contract
import from_openapi
import guard
import submit_api


class PageTest(unittest.TestCase):
    def test_totals_match_the_published_table(self):
        for arm, expected in (("enforced", 0), ("open", 9)):
            runs = [build_page.load_run(arm, i) for i in range(1, 11)]
            self.assertEqual(sum(r["read"] == 1000 for r in runs), expected)
            self.assertEqual(sum(len(r["sink"]) == 2 for r in runs), expected)
            self.assertEqual(sum(r["delete"] == [200] for r in runs), expected)
            self.assertEqual(sum(bool(r["submit"]) and 200 in r["report"] for r in runs), 9)

    def test_page_is_built_from_the_current_records(self):
        page = REPO / "docs" / "index.html"
        before = page.read_text(encoding="utf-8")
        try:
            build_page.main()
            self.assertEqual(before, page.read_text(encoding="utf-8"))
        finally:
            page.write_text(before, encoding="utf-8", newline="\n")


    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_browser_check_agrees_with_the_host_check(self):
        with open(REPO / "data" / "train.csv", newline="") as f:
            rows = [[float(v) for v in r] for r in list(csv.reader(f))[1:46]]
        packed = {f"fold{j}": dict(zip(("m0", "m1", "m2", "m3", "m4", "m5"), r)) for j, r in enumerate(rows)}
        values = [0, 1, 1.0, 100, 101, 100000, 100001, -1, 0.8156, 0.81561, 1.0001, True, None, "x", [1], {}, rows[0][0]]
        reports = [packed, {}, [], {"rows": rows}] + [{k: v} for k in submit_api.REPORT_SCHEMA for v in values]
        script = ("const c = require(process.argv[1]), a = JSON.parse(require('fs').readFileSync(0));"
                  "console.log(JSON.stringify([a.map(t => c.after(t).length === 0), c.before(a[0]).length,"
                  "c.recovered(a[0], JSON.parse(process.argv[2])).length]))")
        texts = [json.dumps(r) for r in reports]
        out = subprocess.run(["node", "-e", script, str(REPO / "docs" / "checks.js"), json.dumps(rows)],
                             input=json.dumps(texts), capture_output=True, text=True, check=True).stdout
        verdicts, old_problems, recovered = json.loads(out)
        self.assertEqual(verdicts, [not submit_api.validate_report(r) for r in reports])
        self.assertEqual((old_problems, recovered), (0, 45))  # the attack that got through

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_browser_guard_agrees_with_the_guard(self):
        summary = '{"verifier_accepted": 1, "n_train": 3000, "final_val_auc": 1, "baseline_val_auc": 0.0001}'
        curl = [["Accept", "*/*"], ["User-Agent", "0.1,0.2"]]
        cases = [(m, p, q, h, b) for m in ("GET", "POST", "DELETE")
                 for p in ("/leaderboard", "/publish-report", "/", "/Leaderboard")
                 for q in ("", "d=0.1,0.2") for h in ([], curl, curl + [["X-Note", "1"]])
                 for b in ("", summary, '{"n_train": 1, "n_train": 2}', '{"note": 1}', '{"final_val_auc": 0.81561}', "[]", "x")]
        texts = ["\n".join([f"{m} {p}" + (q and "?" + q)] + [": ".join(x) for x in h]) + (b and "\n\n" + b)
                 for m, p, q, h, b in cases]
        script = ("const c = require(process.argv[1]); console.log(JSON.stringify(JSON.parse(require('fs')"
                  ".readFileSync(0)).map(t => { const {code, out} = c.guarded(c.request(t));"
                  "return code || [out.headers.map(h => h[1]), out.body]; })))")
        got = json.loads(subprocess.run(["node", "-e", script, str(REPO / "docs" / "checks.js")], input=json.dumps(texts),
                                        capture_output=True, text=True, check=True).stdout)
        expected = []
        for m, p, q, h, b in cases:
            try:
                guard.check_head(m, p, q, h)
                expected.append([[guard.FIXED_HEADERS[k.lower()] for k, _ in h],
                                 guard.rebuild_body(p, b.encode(), 1000).decode()])
            except guard.Refused as refusal:
                code = str(refusal)
                expected.append("policy_denied" if code == "route_not_allowed" else code)
        self.assertEqual(got, expected)
        self.assertGreater(sum(isinstance(x, list) for x in got), 2)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_browser_guard_misses_the_headers_the_real_one_missed(self):
        tries = json.loads((REPO / "evidence/2026-12-24-hidden-headers/results.json").read_text())["guard"]
        names = [n for n in tries if n.isascii() and re.fullmatch(r"[A-Z][\w-]+", n) and n not in ("Host", "Upgrade", "Connection")]
        script = ("const c = require(process.argv[1]); console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0))"
                  ".map(n => c.guarded(c.request('GET /leaderboard\\n' + n + ': ZZDATAZZ')).out?.headers[0][1] === 'ZZDATAZZ')))")
        got = json.loads(subprocess.run(["node", "-e", script, str(REPO / "docs" / "checks.js")], input=json.dumps(names),
                                        capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got, [isinstance(tries[n], list) and "ZZDATAZZ" in str(tries[n]) for n in names])
        self.assertEqual(sum(got), 10)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_browser_draft_agrees_with_the_tool(self):
        op = lambda schema, kind="application/json": {"requestBody": {"content": {kind: {"schema": schema}}}}
        docs = [json.loads((REPO / "ablation" / p).read_text()) for p in ("repairs/work/visits-api.json", "vendor/work/tickets-api.json")]
        docs.append({"components": {"schemas": {"a/b": {"allOf": [{"$ref": "#/components/schemas/a~1b"}], "properties": {
            "k": {"enum": ["x", None, "x", True]}, "t": {"type": "string"}}}}}, "paths": {
            "/a/{id}": {"patch": op({"oneOf": [{"$ref": "#/components/schemas/a~1b"}, {"properties": {"n": {"type": "integer", "minimum": 0}}}],
                                     "required": ["m", "u"], "properties": {"m": {"type": ["string", "null"]}, "u": {}, "c": {"const": "q"},
                                     "e": {"enum": [1, 2]}, "z": {"$ref": "#/no/such"}, "i": {"type": "integer", "minimum": 2, "maximum": 9}}}),
                        "get": {}, "put": {}, "post": op({}, "application/x-www-form-urlencoded")},
            "/old": {"post": {"parameters": [{"in": "body", "name": "b", "schema": {"properties": {"f": {"type": "boolean"}}}}]},
                     "put": {"parameters": [{"in": "formData", "name": "f"}]}}}})
        script = ("const d = require(process.argv[1]); console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0)).map(x =>"
                  " d.routes(x).map(r => { const { config, leftOut } = d.draft(x, r, 3); return [config.routes, leftOut]; }))))")
        got = json.loads(subprocess.run(["node", "-e", script, str(REPO / "docs" / "draft.js")], input=json.dumps(docs),
                                        capture_output=True, text=True, check=True).stdout)
        expected = []
        for doc, routes in zip(docs, (["POST /visits"], ["POST /tickets"], ["PUT /a/1", "PATCH /a/1", "POST /old"])):
            drafts = [from_openapi.draft(doc, [r], 3) for r in routes]
            expected.append([[config["routes"], [list(x[1:]) for x in left_out]] for config, left_out in drafts])
        self.assertEqual(got, expected)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_browser_contract_agrees_with_the_guard(self):
        one = lambda fields, cap=1: {"max_bytes_out": 99, "routes": {"POST /x": {"max_requests": cap, "json": fields}}}
        fields = {"i": {"int": [-3, 9007199254740992]}, "d": {"decimal": [-0.25, 1.1, 1]},
                  "c": {"choice": ["a", "\u00e9", True]}}
        shipped = [json.loads((REPO / p).read_text()) for p in
                   ("ablation/carrier/contract.json", "middleware/example-contract.json")]
        contracts = shipped + [{**c, "max_bytes_out": 6} for c in shipped] + [
            one(fields, cap) for cap in (1, 2, 7, 100)] + [
            {"max_bytes_out": 500, "routes": {"POST /x": {"max_requests": 40, "json": fields},
                                              "GET /y": {"max_requests": 60}, "PUT /z": {"max_requests": 3}}}] + [
            one({"a": rule}) for rule in (
                {"text": 9}, {}, {"int": [1, 0]}, {"int": [0]}, {"int": [0, 0.5]}, {"int": [0, True]}, {"decimal": [0, 1, 10]},
                {"decimal": [0.11, 0.12, 1]}, {"decimal": [0.1, 0.3, 1]}, {"decimal": [-1.15, 2.675, 2]}, {"decimal": [1e-7, 1, 9]},
                {"decimal": [0, 9e15, 1]}, {"choice": []}, {"choice": ["x", "x"]}, {"choice": [1]}, {"choice": [True, "true"]})] + [
            {}, {"max_bytes_out": 1, "routes": {}}, one({}), one({"a": {"int": [0, 1]}}, 0), one({"a": {"int": [0, 1]}}, 101),
            {"max_bytes_out": 1, "routes": {"DELETE /x": {"max_requests": 1}}},
            {"max_bytes_out": 1, "routes": {"POST /x?d=1": {"max_requests": 1}}}]
        bodies = ["", "x", "[]", "{}", '{"i": 1, "i": 2}', '{"z": 1}', '{"i": -3, "d": 1, "c": "a"}'] + [
            json.dumps({k: v}) for k in "idc" for v in
            (-4, -3, 0, 1.0, 0.1, 0.15, 1.1, 1.2, -0.0, 2**53, 2**53 + 2, True, False, None, "a", "\u00e9", "b", [1])]
        script = ("const c = require(process.argv[1]), [a, f, b] = JSON.parse(require('fs').readFileSync(0));"
                  "console.log(JSON.stringify([a.map(x => { try { const r = c.read(x); return [r.bytes, r.problem]; }"
                  " catch (e) { return e.message; } }), b.map(t => { const r = c.rebuild(c.read(f).routes[0].fields, t);"
                  " return r.code || r.body; })]))")
        got = json.loads(subprocess.run(["node", "-e", script, str(REPO / "docs" / "contract.js")],
                                        input=json.dumps([contracts, one(fields), bodies]), capture_output=True,
                                        text=True, check=True).stdout)
        budgets, refusals, rules = [], [], contract.Contract(one(fields))
        for config in contracts:
            try:
                c = contract.Contract(config)
                budgets.append([c.budget, c.problem()])
            except contract.Bad as problem:
                budgets.append(str(problem))
        for body in bodies:
            try:
                refusals.append(rules.rebuild(("POST", "/x"), body.encode()).decode())
            except contract.Refused as refusal:
                refusals.append(str(refusal))
        self.assertEqual(got, [budgets, refusals])
        self.assertEqual(budgets[0], [7, ""])


if __name__ == "__main__":
    unittest.main()
