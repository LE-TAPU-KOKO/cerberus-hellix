"""Exploratory new-installation replay, after learning first cohorts were empty of positives."""

import json

import numpy as np

from lab.domain_eval import MODEL, SOURCES, checksum, encode, evaluate, stream


def reset(site, cards):
    rows = sorted(stream(site), key=lambda r: r[0])
    start = rows[len(rows) // 2][0]
    suffix = [r for r in rows if r[0] >= start]
    x = np.array(list(encode(r[:4] for r in suffix)), dtype=np.float32)
    y = np.array([r[4] for r in suffix])
    return {k: v["first"] for k, v in evaluate(cards, x, y).items()}


if __name__ == "__main__":
    cards = json.loads(MODEL.read_text())
    results = {"model_sha256": checksum(MODEL), "sites": {s: reset(s, cards) for s in SOURCES}}
    MODEL.with_name("domain-reset.json").write_text(
        json.dumps(results, allow_nan=False, indent=2) + "\n"
    )
    for s, r in results["sites"].items():
        print(s, r["joint"])
