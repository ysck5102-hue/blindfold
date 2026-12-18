import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evaluator import evaluate
from verifier import verify


def write_case(tmp, features, preds, labels):
    pred = Path(tmp) / "predictions.csv"
    with open(pred, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prediction"])
        [w.writerow([p]) for p in preds]
    manifest = Path(tmp) / "manifest.json"
    manifest.write_text(json.dumps({
        "features": features,
        "predictions_sha256": hashlib.sha256(pred.read_bytes()).hexdigest(),
    }))
    lab = Path(tmp) / "labels.csv"
    with open(lab, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["label"])
        [w.writerow([y]) for y in labels]
    return pred, manifest, lab


class TestBlindfold(unittest.TestCase):
    def test_honest_submission_accepted_and_scored(self):
        with tempfile.TemporaryDirectory() as tmp:
            pred, manifest, lab = write_case(
                tmp, ["temp", "vibration"], [0.9, 0.1, 0.8, 0.2], [1, 0, 1, 0])
            self.assertEqual(verify(pred, manifest, 4), [])
            self.assertEqual(evaluate(pred, lab), 1.0)

    def test_leak_feature_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            pred, manifest, _ = write_case(
                tmp, ["temp", "leak_score"], [0.9, 0.1], [1, 0])
            problems = verify(pred, manifest, 2)
            self.assertTrue(any("leak" in p for p in problems))

    def test_row_count_and_hash_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            pred, manifest, _ = write_case(tmp, ["temp"], [0.5], [1])
            self.assertTrue(verify(pred, manifest, 2))


if __name__ == "__main__":
    unittest.main()
