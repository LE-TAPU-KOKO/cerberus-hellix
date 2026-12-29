"""Development experiment. Both input archives were previously inspected."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import lightgbm as lgb
import numpy as np
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit

from hellix.shape import BASE, Shape, drift, reference, summarize, vector

from .audit import digest, rows


def load(path):
    data = Counter()
    excluded = 0
    for r in rows(path):
        shape = summarize(r["full_url"])
        if shape and shape.query_bytes:
            data[vector(shape), int(r["label"])] += 1
        else:
            excluded += 1
    return data, excluded


def partition(data):
    groups = sorted({v for v, _ in data})
    idx = np.arange(len(groups))
    train, rest = next(
        GroupShuffleSplit(n_splits=1, test_size=0.35, random_state=42).split(idx, groups=idx)
    )
    valid, test = next(
        GroupShuffleSplit(n_splits=1, test_size=0.5, random_state=42).split(rest, groups=rest)
    )
    return [{groups[i] for i in ids} for ids in (train, rest[valid], rest[test])]


def arrays(data, groups):
    items = [(v, y, n) for (v, y), n in data.items() if v in groups]
    x, y, w = map(np.array, zip(*items, strict=True))
    if set(y) != {0, 1}:
        raise ValueError("Need both labels")
    return x.astype(np.float32), y, w


def train(training, secondary, folder):
    a, ex = load(training)
    b, ex2 = load(secondary)
    fit, val, test = partition(a)
    transfer = {v for v, _ in b} - fit - val - test
    x, y, w = arrays(a, fit)
    profile = [
        [[cut, sum(row[i] <= cut for row in fit) / len(fit)] for cut in cuts]
        for i, cuts in enumerate(reference(list(fit)))
    ]
    model = lgb.train(
        {
            "objective": "binary",
            "learning_rate": 0.06,
            "num_leaves": 12,
            "num_threads": 2,
            "seed": 42,
            "deterministic": True,
            "force_col_wise": True,
            "verbosity": -1,
        },
        lgb.Dataset(x, label=y, weight=np.sqrt(w)),
        num_boost_round=100,
    )
    x, y, w = arrays(a, val)
    pred = model.predict(x, num_threads=2)
    threshold = max(
        0.5,
        float(
            np.nextafter(
                np.quantile(np.repeat(pred[y == 0], w[y == 0]), 0.99, method="higher"), np.inf
            )
        ),
    )

    def metrics(data, groups):
        x, y, w = arrays(data, groups)
        scores = model.predict(x, num_threads=2)
        preds = scores >= threshold
        tn, fp, fn, tp = confusion_matrix(y, preds, sample_weight=w).ravel().tolist()
        return {
            "drift": drift(list(groups), profile),
            "groups": len(groups),
            "rows": int(w.sum()),
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "f1": float(f1_score(y, preds, sample_weight=w)),
            "average_precision": float(average_precision_score(y, scores, sample_weight=w)),
            "fpr": fp / (fp + tn),
            "recall": tp / (tp + fn),
        }

    model.save_model(str(folder / "shape.txt"))
    sha = hashlib.sha256((folder / "shape.txt").read_bytes()).hexdigest()
    card = {
        "reference": profile,
        "fields": list(Shape.model_fields),
        "sha256": sha,
        "version": "shape-v2-" + sha[:10],
        "threshold": threshold,
        "inputs": [digest(training), digest(secondary)],
        "excluded": [ex, ex2],
        "train_groups": len(fit),
        "validation_groups": len(val),
        "held_out": metrics(a, test),
        "transfer": metrics(b, transfer),
    }
    (folder / "manifest.json").write_text(json.dumps(card, indent=2), encoding="utf8")
    print(json.dumps(card, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("training", type=Path)
    p.add_argument("secondary", type=Path)
    p.add_argument("--output", type=Path, default=BASE)
    args = p.parse_args()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    if args.output.exists():
        raise SystemExit("Choose a fresh --output")
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        candidate = Path(tmp) / "candidate"
        candidate.mkdir()
        train(args.training, args.secondary, candidate)
        candidate.rename(args.output)
