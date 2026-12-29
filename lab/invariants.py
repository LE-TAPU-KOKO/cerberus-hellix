"""Exploratory transfer follow-up. Only the adaptation arm calibrates on external benign rows."""

import argparse
import json
import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from lab.transfer import DEV, EXTERNAL, OUTPUT, ROOT, Domain, examples, files, metrics, normalize


def fragments(value):
    path, _, query = value.partition("?")
    for part in path.split("/") + [f.partition("=")[2] for f in query.split("&")]:
        if not part:
            continue
        text = re.sub(r"\d+", "0", normalize(part))
        for size in range(3, 6):
            for i in range(len(text) - size + 1):
                yield text[i : i + size]
        atoms = re.findall(r"\w+|[^\w\s]", text)
        classes = ["A" if t.isalnum() and t != "0" else t for t in atoms]
        for size in (2, 3, 4):
            for i in range(len(classes) - size + 1):
                yield "S:" + " ".join(classes[i : i + size])


encoder = HashingVectorizer(
    analyzer=fragments,
    n_features=2**20,
    alternate_sign=False,
    binary=True,
    norm=None,
    dtype=np.float32,
)


def fit(domains):
    lifts = []
    for d in domains:
        x = encoder.transform(d.targets)
        # One vote per distinct target/label. Repeated popular routes cannot dominate.
        pos = np.asarray(x[(d.y == 1) & ~d.cal].sum(axis=0)).ravel()
        neg = np.asarray(x[(d.y == 0) & ~d.cal].sum(axis=0)).ravel()
        odds = ((pos + 1) / (neg + 1)) * (((d.y == 0) & ~d.cal).sum() / ((d.y == 1) & ~d.cal).sum())
        lifts.append(np.where(pos >= 4, np.maximum(0, np.log(odds)), 0))
    a, b, c = lifts
    return {"shared": np.minimum(np.maximum(a, b), c), "union": np.maximum.reduce(lifts)}


def predict(d, weights):
    x = encoder.transform(d.targets)
    return {k: np.log1p(np.asarray(x @ np.maximum(0, w - 2)).ravel()) for k, w in weights.items()}


def study(old):
    paths = files(old)
    dev = [Domain(n, examples(n, paths[n]), set()) for n in DEV]
    weights = fit(dev)
    scores = [predict(d, weights) for d in dev]
    cuts = {k: 0.0 for k in weights}
    for d, p in zip(dev, scores, strict=True):
        m = d.cal & (d.y == 0)
        for k in weights:
            cuts[k] = max(
                cuts[k], float(np.quantile(np.repeat(p[k][m], d.w[m]), 0.99, method="higher"))
            )
    cuts = {k: float(np.nextafter(np.float32(t), np.float32(np.inf))) for k, t in cuts.items()}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUTPUT / "invariants.npz", **weights)
    seen = set().union(*(set(d.keys) for d in dev))
    results = {}
    adaptation = {}
    for n in EXTERNAL:
        d = Domain(n, examples(n, paths[n]), seen)
        scores = predict(d, weights)
        results[n] = {k: metrics(d, p, cuts[k], np.ones(len(p), bool)) for k, p in scores.items()}
        adaptation[n] = {}
        m = d.cal & (d.y == 0)
        for k, p in scores.items():
            local = np.quantile(np.repeat(p[m], d.w[m]), 0.99, method="higher")
            cut = float(np.nextafter(np.float32(local), np.float32(np.inf)))
            adaptation[n][k] = {
                "before": metrics(d, p, cuts[k], ~d.cal),
                "after": metrics(d, p, cut, ~d.cal),
            }
    return {
        "study": "exploratory reuse of v1 external cohorts",
        "nonzero": {k: int((w > 2).sum()) for k, w in weights.items()},
        "external": results,
        "adaptation": adaptation,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sih", type=Path)
    args = parser.parse_args()
    (ROOT / "docs/invariants.json").write_text(
        json.dumps(study(args.sih), indent=2) + "\n", encoding="utf8"
    )
