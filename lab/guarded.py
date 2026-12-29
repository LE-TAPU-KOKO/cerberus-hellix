"""Exploratory source-retention constraint. Keep the earlier retention probe independent."""

import json
from collections import Counter

import numpy as np

from hellix.inductive import RetentionGuard, encode, head, load, run
from lab.inductive_eval import ROOT, SITES, dataset, retention, summarize
from lab.inductive_train import domains


def study():
    w, limits = load()
    dev = domains()
    if any(len(v[2]) < 2560 for v in dev.values()):
        raise ValueError("Guard data overlaps the original reference")
    xg = np.concatenate([d[2][-512:] for d in dev.values()])
    yg = np.concatenate([d[3][-512:] for d in dev.values()])
    before = retention(w, head(w))
    report = {}
    for site in SITES:
        guard = RetentionGuard(w, xg, yg)
        data = sorted(dataset(site, Counter()), key=lambda r: r[0])
        x, y, t, truth = encode(data)
        del data
        scores, flags, group, params, steps = run(
            x, y, t, w, limits, local=True, adapt=True, guard=guard
        )
        after = retention(w, params)
        report[site] = {
            "steps": steps,
            "constrained": guard.constrained,
            "baseline": guard.baseline,
            "limit": guard.limit,
            "peak": guard.peak,
            "probe_before": before,
            "probe_after": after,
            "performance": summarize(scores, flags, group, truth),
        }
        print(site, guard.constrained, after, flush=True)
        del x, y, t, truth
    return report


if __name__ == "__main__":
    (ROOT / "docs/inductive-guard.json").write_text(
        json.dumps(study(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
