"""Follow-up to the initial simulations. These cohorts share a generator."""

import json

import numpy as np
from sklearn.linear_model import LogisticRegression

from lab.context_data import ROOT
from lab.signed_replay import evaluate, feature
from lab.signed_stress import simulate


def pooled():
    training = []
    calibration = {}
    for site, seed in [("office", 310), ("shared", 421), ("remote", 420)]:
        batch, truth = simulate(site, 4000 if site == "office" else 2000, seed)
        split = len(batch) * 3 // 4
        calibration[site] = []
        for i, (k, r, g) in enumerate(batch):
            x = feature(r, g)
            if x is None:
                continue
            if i < split:
                training.append((x[:7], truth[k]))
            elif truth[k] == 0:
                calibration[site].append(x[:7])
    x, y = zip(*training, strict=True)
    clf = LogisticRegression(max_iter=500).fit(x, y)
    thresholds = {
        k: float(np.quantile(clf.decision_function(x), 0.99, method="higher"))
        for k, x in calibration.items()
    }
    return {
        "weights": clf.coef_[0].tolist() + [0.0] * 3,
        "bias": float(clf.intercept_[0]),
        "cutoff": max(thresholds.values()),
        "limits": thresholds,
    }


if __name__ == "__main__":
    model = pooled()
    initial = json.loads((ROOT / "docs/signed-stress.json").read_text())["model"]
    output = {"model": model, "synthetic": {}}
    for site, seed, rates, pool in [
        ("branch", 701, (0.04, 0.14, 0.11), 0.35),
        ("mobile", 702, (0.09, 0.35, 0.12), 0.08),
        ("enrolled", 703, None, None),
    ]:
        batch, y = simulate(site, 2000, seed, rates=rates, pool=pool)
        original = evaluate(batch, y, initial)["first"]
        original["pooled"] = evaluate(batch, y, model)["first"]["learned"]
        output["synthetic"][site] = original
        print(
            site,
            [
                (k, r["tp"], r["marked"], r["flags"], round(r["background_per_100k"], 2))
                for k, r in original.items()
            ],
            flush=True,
        )
    (ROOT / "docs/context-transfer.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
