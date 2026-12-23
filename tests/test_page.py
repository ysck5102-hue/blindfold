"""The replay page must match the records it claims to show."""
import csv
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "docs"))
sys.path.insert(0, str(REPO / "middleware"))
import build_page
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


if __name__ == "__main__":
    unittest.main()
