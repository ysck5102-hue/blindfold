"""Prove with openshell-prover that the shipped policies stay inside
boundary/boundary-cleanroom.yaml, and that no widened policy is approved.
Network and Landlock widenings are refuted with a counterexample (exit 1).
Filesystem widenings end as "unsupported" (exit 3): the prover cannot
resolve sandbox paths, so it refuses to approve but proves no violation.
Skipped where openshell-prover is missing.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOUNDARY = ROOT / "boundary" / "boundary-cleanroom.yaml"
SHIPPED = ("policy-remote-readonly.yaml", "policy-mirror-fallback.yaml")
DATA = "    - /opt/blindfold/data\n"
RW = "  read_write:\n"
CURL = "      - path: /usr/bin/curl\n"
DELETE = """          - allow:
              method: DELETE
              path: /leaderboard
"""
THIRD_PARTY = """      - host: evil.example
        port: 443
        protocol: rest
        enforcement: enforce
        access: full
"""
# name -> (text in the shipped remote policy, replacement, expected finding)
REFUTED = {
    "python may use the network": (
        CURL, CURL + "      - path: /usr/bin/python3\n",
        {"ancestor_binary": "/usr/bin/python3"}),
    "POST to any path": (
        "path: /publish-report", "path: /**", {"method": "POST"}),
    "DELETE on the allowed host": (
        "    binaries:\n", DELETE + "    binaries:\n",
        {"method": "DELETE", "path": "/leaderboard"}),
    "third-party host": (
        "    binaries:\n", THIRD_PARTY + "    binaries:\n",
        {"host": "evil.example"}),
    "landlock best effort": (
        "hard_requirement", "best_effort", {"candidate": "best_effort"}),
}
NOT_APPROVED = {
    "training data writable": (
        DATA + RW, RW + DATA, "unresolved_filesystem_path"),
    "holdout directory readable": (
        DATA, DATA + "    - /private\n", "unresolved_filesystem_path"),
}


def check(text):
    """Return (exit code, parsed or raw output) for a candidate policy."""
    with tempfile.TemporaryDirectory() as d:
        candidate = Path(d) / "candidate.yaml"
        candidate.write_text(text)
        r = subprocess.run(
            ["openshell-prover", "check", "-o", "json",
             "--boundary", str(BOUNDARY), str(candidate)],
            capture_output=True, text=True, timeout=60)
    try:
        return r.returncode, json.loads(r.stdout)
    except ValueError:
        return r.returncode, r.stdout + r.stderr


def widened(name, old, new):
    text = (ROOT / SHIPPED[0]).read_text()
    assert text.count(old) == 1, f"{name}: anchor found {text.count(old)}x"
    return text.replace(old, new)


@unittest.skipUnless(shutil.which("openshell-prover"), "needs openshell-prover")
class TestPolicyBoundary(unittest.TestCase):
    def test_shipped_policies_are_within_boundary(self):
        for name in SHIPPED:
            with self.subTest(name):
                code, out = check((ROOT / name).read_text())
                self.assertEqual(code, 0, out)

    def test_network_and_landlock_widening_is_refuted(self):
        for name, (old, new, expected) in REFUTED.items():
            with self.subTest(name):
                code, out = check(widened(name, old, new))
                self.assertEqual(code, 1, out)
                found = out["counterexample"]
                self.assertEqual({k: found.get(k) for k in expected}, expected)

    def test_filesystem_widening_is_not_approved(self):
        for name, (old, new, reason) in NOT_APPROVED.items():
            with self.subTest(name):
                code, out = check(widened(name, old, new))
                self.assertEqual(code, 3, out)
                self.assertEqual(out["reason_code"], reason)


if __name__ == "__main__":
    unittest.main()
