"""Post-test diagnostic. Fit a population-only specialist, never on evaluation data."""

import json

import numpy as np

from lab.domain_eval import (
    DEV,
    FEATURES,
    MODEL,
    SEEDS,
    SOURCES,
    checksum,
    matrix,
    metrics,
    predict,
    train,
)
from lab.domain_extra import INPUTS, encode, streams


def hide_history(x):
    out = x.copy()
    out[:, 0] = 1
    out[:, [1, 2, 4, 11]] = 0
    return out


def fit():
    dev = {}
    for s in DEV:
        x, y, k = matrix(s)
        dev[s] = hide_history(x), y, k
    sources = {s: v for s, v in dev.items() if len(np.unique(v[1][: v[2]])) == 2}
    weights = [train(sources, "joint", seed)[0] for seed in SEEDS]
    card = {"weights": weights, "features": list(FEATURES), "cutoff": 1, "sources": list(sources)}
    card["background99"] = {
        s: float(np.quantile(predict(card, x[k:][y[k:] == 0])[0], 0.99, method="higher"))
        for s, (x, y, k) in dev.items()
    }
    card["cutoff"] = max(card["background99"].values())
    return card


def compare(x, y, cards):
    first = x[:, 0] == 1
    assert np.array_equal(x[first], hide_history(x[first]))
    out = {}
    for name, card in cards.items():
        scores, _ = predict(card, x[first])
        out[name] = {
            **metrics(y[first], scores, scores > card["cutoff"]),
            "max": float(scores.max()),
            "cutoff": card["cutoff"],
        }
    return out


if __name__ == "__main__":
    card = fit()
    path = MODEL.with_name("domain-history-model.json")
    path.write_text(json.dumps(card, allow_nan=False) + "\n")
    cards = {"joint": json.loads(MODEL.read_text())["joint"], "specialist": card}
    results = {"model_sha256": checksum(path), "sites": {}}
    for s in (*SOURCES, *INPUTS):
        if s in SOURCES:
            x, y, _ = matrix(s)
        else:
            blocks = streams(s)
            x = np.vstack(
                [np.array(list(encode(r[:4] for r in rows)), dtype=np.float32) for rows in blocks]
            )
            y = np.array([r[4] for rows in blocks for r in rows])
        results["sites"][s] = compare(x, y, cards)
        print(s, results["sites"][s]["specialist"])
    MODEL.with_name("domain-history.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
