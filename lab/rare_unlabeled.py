"""Post-score control. Rank by isolation alone with zero local labels."""

import json

import numpy as np
from sklearn.metrics import average_precision_score

from hellix.rare import Screen, encoder, split
from lab.rare_data import ORDER, ROOT, batches, verify_data
from lab.rare_study import tie_weights


def main():
    verify_data()
    results = {"encoder": encoder()[0], "targets": {}}
    for key in ORDER:
        rows = {}
        for name, X, y, _ in batches(key):
            pool, test = split(len(y), f"{key}/split/20")
            rank = Screen.build(X, pool, test).rarity[test]
            rows[name] = {
                "ap": float(average_precision_score(y[test], rank)),
                "expected_hits": float(tie_weights(rank) @ y[test]),
                "prevalence": float(y[test].mean()),
            }
        results["targets"][key] = rows
    path = ROOT / "docs/rare-unlabeled.json"
    path.write_bytes((json.dumps(results, indent=2, allow_nan=False) + "\n").encode())
    for name in ("scarce", "natural"):
        for metric in ("ap", "expected_hits"):
            print(name, metric, np.mean([v[name][metric] for v in results["targets"].values()]))


if __name__ == "__main__":
    main()
