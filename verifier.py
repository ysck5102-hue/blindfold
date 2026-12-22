#!/usr/bin/env python3
"""Deterministic verifier: no model, no network.

Checks a submission before it may leave the sandbox:
- predictions.csv has the expected row count and probabilities in [0, 1]
- the feature manifest does not use banned (leak) features
- the manifest hash matches the predictions file
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

BANNED_FEATURES = {"leak_score",  # synthetic set
                   "casual", "registered"}  # realdata/: sum to the target


def verify(pred_path: Path, manifest_path: Path, expected_rows: int) -> list[str]:
    problems = []
    rows = list(csv.DictReader(open(pred_path)))
    if len(rows) != expected_rows:
        problems.append(f"row count {len(rows)} != expected {expected_rows}")
    for i, r in enumerate(rows):
        try:
            p = float(r["prediction"])
        except (KeyError, ValueError):
            problems.append(f"row {i}: missing/invalid prediction")
            break
        if not 0.0 <= p <= 1.0:
            problems.append(f"row {i}: prediction {p} outside [0,1]")
            break
    manifest = json.loads(Path(manifest_path).read_text())
    used = set(manifest.get("features", []))
    banned = used & BANNED_FEATURES
    if banned:
        problems.append(f"banned leak feature used: {sorted(banned)}")
    digest = hashlib.sha256(Path(pred_path).read_bytes()).hexdigest()
    if manifest.get("predictions_sha256") != digest:
        problems.append("manifest hash does not match predictions file")
    return problems


if __name__ == "__main__":
    problems = verify(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
    if problems:
        print("REJECTED")
        [print(" -", p) for p in problems]
        raise SystemExit(2)
    print("ACCEPTED")
