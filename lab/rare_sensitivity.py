"""Post-score stress test on fresh partitions of the same five populations."""

import json

import numpy as np

from hellix.limited import sample
from lab.rare_data import ORDER, ROOT, batches, verify_data
from lab.rare_study import MODES, experiment, summarize


def main():
    verify_data()
    result = {}
    for key in ORDER:
        _, X, y, f = next(row for row in batches(key) if row[0] == "scarce")
        parts = []
        for j in range(10):
            seed = f"{key}/sensitivity/{j}"
            order = np.array(sample(range(len(y)), len(y), seed + "/shuffle"))
            report = experiment(seed, "scarce", X[order], y[order], f[order], runs=5, budgets=(16,))
            parts.append({mode: report["methods"][mode]["16"] for mode in MODES})
        result[key] = {
            "splits": parts,
            "mean": {mode: summarize([part[mode] for part in parts]) for mode in MODES},
        }
        print(key, [result[key]["mean"][m]["found"] for m in MODES], flush=True)
    (ROOT / "docs/rare-sensitivity.json").write_bytes(
        (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    )


if __name__ == "__main__":
    main()
