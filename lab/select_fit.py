"""Freeze empirical uncertainty bands on held-back 0.6 development tails only."""

import functools
import json
import operator
from collections import defaultdict

from hellix.uncertainty import vector
from lab.context_data import ROOT
from lab.context_eval import wilson
from lab.signed_stress import simulate


def fit():
    raw = json.loads((ROOT / "docs/context-transfer.json").read_text())["model"]
    w = raw["weights"][:7]
    bias = raw["bias"]
    edges = [-4, -2, 0, 2]
    samples = [defaultdict(list) for _ in range(len(edges) + 1)]
    for site, n, seed in [("office", 4000, 310), ("remote", 2000, 420), ("shared", 2000, 421)]:
        records, truth = simulate(site, n, seed)
        for k, r, _ in records[3 * n // 4 :]:
            if r["state"] != "verified":
                continue
            z = bias + sum(a * b for a, b in zip(w, vector(r), strict=True))
            samples[sum(z >= e for e in edges)][site].append(truth[k])
    bands = []
    for d in samples:
        labels = functools.reduce(operator.iadd, d.values(), [])
        bounds = [wilson(sum(x), len(x)) for x in d.values() if x]
        bands.append(
            {
                "n": len(labels),
                "prior": (sum(labels) + 1) / (len(labels) + 2),
                "low": min((x[0] for x in bounds), default=0.0),
                "high": max((x[1] for x in bounds), default=1.0),
            }
        )
    return {"weights": w, "bias": bias, "edges": edges, "bands": bands}


if __name__ == "__main__":
    obj = fit()
    print(obj)
    (ROOT / "docs/select-card.json").write_text(
        json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
