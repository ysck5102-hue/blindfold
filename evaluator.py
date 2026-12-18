#!/usr/bin/env python3
"""Holdout evaluator. Runs OUTSIDE the sandbox; the agent never sees labels."""
import csv
import sys
from pathlib import Path

from experiment import auc


def evaluate(pred_path: Path, labels_path: Path) -> float:
    preds = [float(r["prediction"]) for r in csv.DictReader(open(pred_path))]
    labels = [int(r["label"]) for r in csv.DictReader(open(labels_path))]
    assert len(preds) == len(labels), "length mismatch"
    return auc(preds, labels)


if __name__ == "__main__":
    score = evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"holdout AUC {score:.3f}")
