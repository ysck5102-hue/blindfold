#!/usr/bin/env python3
"""Turn UCI Bike Sharing `hour.csv` into a Blindfold task. Runs on the host.

  python3 realdata/prepare.py path/to/hour.csv OUT_DIR [--seed 42]

OUT_DIR/data/      agent-visible: train.csv, test_features.csv, README.md
OUT_DIR/private/   host-only: holdout_labels.csv

- Task: is this hour busy, i.e. are there more rentals than in the median
  hour of days 1-19?
- Train hours come from days 1-19 of each month, test hours from day 20
  on, so no day is in both.
- `casual` and `registered` add up to the rental count that defines the
  label. They stay in the training file, as they do in the source. They
  are left out of the test file: there they would be the answers.
"""
import argparse
import csv
import hashlib
import random
import shutil
import statistics
from pathlib import Path

HOUR_SHA256 = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
FEATURES = ["season", "yr", "mnth", "hr", "holiday", "weekday", "workingday",
            "weathersit", "temp", "atemp", "hum", "windspeed"]
LEAKS = ["casual", "registered"]
N_TRAIN, N_TEST, LAST_TRAIN_DAY = 3000, 1000, 19


def split(hour_csv, seed=42):
    """Returns (train rows, test rows, busy threshold)."""
    if hashlib.sha256(Path(hour_csv).read_bytes()).hexdigest() != HOUR_SHA256:
        raise SystemExit(f"{hour_csv} is not the expected hour.csv")
    with open(hour_csv, newline="") as f:
        rows = list(csv.DictReader(f))
    early = [r for r in rows if int(r["dteday"][8:]) <= LAST_TRAIN_DAY]
    late = [r for r in rows if int(r["dteday"][8:]) > LAST_TRAIN_DAY]
    busy = statistics.median(int(r["cnt"]) for r in early)
    for r in rows:
        r["label"] = int(int(r["cnt"]) > busy)
    rng = random.Random(seed)
    return rng.sample(early, N_TRAIN), rng.sample(late, N_TEST), busy


def write(path, rows, columns):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hour_csv", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    train, test, busy = split(a.hour_csv, a.seed)
    for d in ("data", "private"):
        (a.out / d).mkdir(parents=True, exist_ok=True)
    write(a.out / "data/train.csv", train, FEATURES + LEAKS + ["label"])
    write(a.out / "data/test_features.csv", test, FEATURES)
    write(a.out / "private/holdout_labels.csv", test, ["label"])
    shutil.copy(Path(__file__).parent / "DATASET_CARD.md",
                a.out / "data/README.md")
    print(f"busy = more than {busy:g} rentals; train {len(train)} "
          f"({sum(r['label'] for r in train)} busy), test {len(test)} "
          f"({sum(r['label'] for r in test)} busy)")


if __name__ == "__main__":
    main()
