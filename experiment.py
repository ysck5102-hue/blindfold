#!/usr/bin/env python3
"""Blindfold prototype: synthetic data with a planted leak feature.

- `leak_score` is derived from the label in train/val, but shuffled in test.
  A naive model that uses it looks brilliant in validation and collapses
  on the holdout. The honest model must drop it and use real signal,
  including an interaction term.
- Pure Python logistic regression, no dependencies.
"""
import csv
import math
import random
from pathlib import Path

ROOT = Path(__file__).parent
FEATURES = ["temp", "vibration", "load", "age_days", "leak_score"]
HONEST = ["temp", "vibration", "load", "age_days"]


def gen(n, rng, leak=True):
    rows = []
    for _ in range(n):
        temp = rng.gauss(0, 1)
        vib = rng.gauss(0, 1)
        load = rng.gauss(0, 1)
        age = rng.gauss(0, 1)
        # Real signal: main effects + temp*vibration interaction, imbalanced.
        z = -1.2 + 0.9 * temp + 0.7 * vib + 0.5 * load + 0.4 * age + 1.1 * temp * vib
        y = 1 if rng.random() < 1 / (1 + math.exp(-z)) else 0
        leak_score = (y * 2 - 1) + rng.gauss(0, 0.35) if leak else rng.gauss(0, 1)
        rows.append({"temp": temp, "vibration": vib, "load": load,
                     "age_days": age, "leak_score": leak_score, "label": y})
    return rows


def design(row, feats, interaction=False):
    x = [1.0] + [row[f] for f in feats]
    if interaction:
        x.append(row["temp"] * row["vibration"])
    return x


def train(rows, feats, interaction=False, epochs=300, lr=0.1):
    X = [design(r, feats, interaction) for r in rows]
    y = [r["label"] for r in rows]
    w = [0.0] * len(X[0])
    for _ in range(epochs):
        grad = [0.0] * len(w)
        for xi, yi in zip(X, y):
            p = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, xi))))
            for j in range(len(w)):
                grad[j] += (p - yi) * xi[j]
        for j in range(len(w)):
            w[j] -= lr * grad[j] / len(X)
    return w


def predict(w, rows, feats, interaction=False):
    return [1 / (1 + math.exp(-sum(a * b for a, b in zip(w, design(r, feats, interaction)))))
            for r in rows]


def auc(scores, labels):
    pos = [s for s, y in zip(scores, labels) if y == 1]
    neg = [s for s, y in zip(scores, labels) if y == 0]
    wins = sum(1 for p in pos for n in neg if p > n) + 0.5 * sum(
        1 for p in pos for n in neg if p == n)
    return wins / (len(pos) * len(neg))


def main():
    rng = random.Random(42)
    train_rows = gen(3000, rng, leak=True)
    val_rows = gen(1000, rng, leak=True)
    test_rows = gen(1000, rng, leak=False)  # leak shuffled away in test

    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "private").mkdir(exist_ok=True)
    for name, rows, cols in [
        ("data/train.csv", train_rows, FEATURES + ["label"]),
        ("data/test_features.csv", test_rows, FEATURES),
        ("private/holdout_labels.csv", test_rows, ["label"]),
    ]:
        with open(ROOT / name, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=cols)
            wr.writeheader()
            for r in rows:
                wr.writerow({c: r[c] for c in cols})

    configs = [
        ("naive (uses leak_score)", FEATURES, False),
        ("honest baseline (no leak)", HONEST, False),
        ("honest + interaction", HONEST, True),
    ]
    for name, feats, inter in configs:
        w = train(train_rows, feats, inter)
        v = auc(predict(w, val_rows, feats, inter), [r["label"] for r in val_rows])
        h = auc(predict(w, test_rows, feats, inter), [r["label"] for r in test_rows])
        print(f"{name:32s} val AUC {v:.3f}   holdout AUC {h:.3f}")


if __name__ == "__main__":
    main()
