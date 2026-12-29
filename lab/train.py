"""Train a small CPU ensemble with independent fusion, threshold and test groups."""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import lightgbm as lgb
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from torch import nn

from hellix.detection import BUNDLE, CONTRACT, Ensemble, features, normalize, session, sigmoid

from .audit import digest, rows

SEED = 42


def dataset(path):
    grouped = {}
    skipped = 0
    for row in rows(path):
        p = normalize(row["full_url"])
        if len(p) <= 1:
            skipped += 1
            continue
        grouped.setdefault(p, Counter())[int(row["label"])] += 1
    clean = {p: next(iter(y)) for p, y in grouped.items() if len(y) == 1}
    if set(clean.values()) != {0, 1}:
        raise ValueError("Both binary classes required")
    return (
        clean,
        {
            "distinct": len(grouped),
            "ambiguous": len(grouped) - len(clean),
            "excluded_rows": skipped + sum(sum(y.values()) for y in grouped.values() if len(y) > 1),
            "sha256": digest(path),
        },
        set(grouped),
    )


def partitions(labels):
    def cut(ids, f):
        return train_test_split(ids, test_size=f, stratify=labels[ids], random_state=SEED)

    fit, remainder = cut(np.arange(len(labels)), 0.4)
    fusion, remaining = cut(remainder, 0.625)
    threshold, test = cut(remaining, 0.6)
    return fit, fusion, threshold, test


class ByteCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(257, 16, padding_idx=0)
        self.conv = nn.Sequential(nn.Conv1d(16, 32, 5), nn.ReLU(), nn.Conv1d(32, 24, 3), nn.ReLU())
        self.head = nn.Linear(24, 1)

    def forward(self, path):
        hidden = self.conv(self.embedding(path).transpose(1, 2))
        return self.head(hidden.amax(dim=2)).flatten()


def metrics(y, score, threshold):
    pred = score >= threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel().tolist()
    return {
        "n": len(y),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "f1": float(f1_score(y, pred, zero_division=0)),
        "ap": float(average_precision_score(y, score)),
        "brier": float(brier_score_loss(y, score)),
        "fpr": fp / max(fp + tn, 1),
        "recall": tp / max(tp + fn, 1),
    }


def fit_bundle(source, secondary, dest):
    torch.set_num_threads(3)
    torch.manual_seed(SEED)
    data, meta, seen = dataset(source)
    transfer, meta2, _ = dataset(secondary)
    paths = sorted(data)
    fresh = sorted(set(transfer) - seen)
    y = np.array([data[p] for p in paths])
    z = np.array([transfer[p] for p in fresh])
    train, blend, tune, test = partitions(y)
    print("Partition sizes", len(train), len(blend), len(tune), len(test), len(fresh), flush=True)
    tokens, x = features(paths + fresh)
    net = ByteCNN()
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.003)
    loss = nn.BCEWithLogitsLoss()
    inputs = torch.from_numpy(tokens)
    targets = torch.tensor(y, dtype=torch.float32)
    for _ in range(8):
        for batch in torch.tensor(train)[torch.randperm(len(train))].split(96):
            optimizer.zero_grad()
            loss(net(inputs[batch]), targets[batch]).backward()
            optimizer.step()
    net.eval()
    torch.onnx.export(
        net,
        inputs[:3],
        str(dest / "text.onnx"),
        input_names=["path"],
        output_names=["logit"],
        dynamic_axes={"path": {0: "batch"}, "logit": {0: "batch"}},
        opset_version=17,
        dynamo=False,
    )
    model = lgb.train(
        {
            "objective": "binary",
            "num_threads": 2,
            "num_leaves": 15,
            "seed": SEED,
            "learning_rate": 0.06,
            "verbosity": -1,
            "deterministic": True,
            "force_col_wise": True,
        },
        lgb.Dataset(x[train], label=y[train]),
        num_boost_round=80,
    )
    model.save_model(str(dest / "trees.txt"))
    runtime = session(dest / "text.onnx")
    cnn = np.concatenate(
        [runtime.run(None, {"path": tokens[i : i + 128]})[0] for i in range(0, len(tokens), 128)]
    )
    with torch.no_grad():
        native = np.concatenate([net(b).numpy() for b in inputs.split(128)])
        parity = float(np.max(np.abs(native - cnn)))
        if parity > 1e-4:
            raise ValueError("ONNX parity failure")
    logits = np.column_stack([cnn, model.predict(x, raw_score=True, num_threads=2)])
    stack = LogisticRegression().fit(logits[blend], y[blend])
    scores = stack.predict_proba(logits)[:, 1]
    negatives = scores[tune][y[tune] == 0]
    threshold = max(0.5, float(np.nextafter(np.quantile(negatives, 0.99, method="higher"), np.inf)))

    def evaluate(idx, labels):
        if len(set(labels)) != 2:
            raise ValueError("Both classes required for transfer evaluation")
        return {
            k: metrics(labels, s, t)
            for k, s, t in [
                ("cnn", sigmoid(logits[idx, 0]), 0.5),
                ("trees", sigmoid(logits[idx, 1]), 0.5),
                ("ensemble", scores[idx], threshold),
            ]
        }

    hashes = {name: digest(dest / name) for name in ["text.onnx", "trees.txt"]}
    card = {
        "contract": CONTRACT,
        "version": "path-v1-" + hashes["text.onnx"][:10],
        "seed": SEED,
        "stack": [*stack.coef_[0].tolist(), float(stack.intercept_[0])],
        "threshold": threshold,
        "artifacts": hashes,
        "primary": meta,
        "secondary": meta2,
        "parity_error": parity,
        "groups": {
            "fit": len(train),
            "fusion": len(blend),
            "threshold": len(tune),
            "test": len(test),
        },
        "evaluation": {
            "held_out": evaluate(test, y[test]),
            "transfer": evaluate(np.arange(len(paths), len(tokens)), z),
        },
    }
    (dest / "manifest.json").write_text(json.dumps(card, indent=2), encoding="utf8")
    predictions = list(Ensemble(dest).predict([paths[i] for i in test]))
    np.testing.assert_allclose([r["score"] for r in predictions], scores[test], atol=1e-5)
    return card


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("training", type=Path)
    p.add_argument("transfer", type=Path)
    p.add_argument("--output", type=Path, default=BUNDLE)
    args = p.parse_args()
    if args.output.exists():
        raise SystemExit("Choose a new --output. Existing models are never overwritten.")
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        folder = Path(tmp) / "candidate"
        folder.mkdir()
        result = fit_bundle(args.training, args.transfer, folder)
        folder.rename(args.output)
        print(json.dumps(result, indent=2))
