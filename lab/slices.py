"""Diagnostic only. Reuse the frozen exploratory weights and verify row parity."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from lab.invariants import predict
from lab.transfer import DEV, EXTERNAL, OUTPUT, ROOT, Domain, digest, examples, files, group, target


def study(old):
    paths = files(old)
    original = json.loads((ROOT / "docs/transfer-results.json").read_text())
    extra = json.loads((ROOT / "docs/invariants.json").read_text())
    if any(digest(p) != original["sha256"][p.name] for subset in paths.values() for p in subset):
        raise ValueError("Inputs changed. Reproduce the frozen study before slicing.")
    weights = np.load(OUTPUT / "invariants.npz", allow_pickle=False)
    seen = {group(v) for n in DEV for value, _ in examples(n, paths[n]) if (v := target(value))}
    result = {}
    for n in EXTERNAL:
        families = defaultdict(Counter)

        def labels(site, by_target):
            for value, name in examples(site, paths[site], families=True):
                v = target(value)
                pos = int(name not in ("Valid", "normal"))
                if v and group(v) not in seen:
                    by_target[v, pos][name] += 1
                yield value, pos

        d = Domain(n, labels(n, families), seen)
        scores = predict(d, weights)
        result[n] = {}
        for mode in ["all", "before", "after"]:
            result[n][mode] = {}
            for k, p in scores.items():
                metric = (
                    extra["external"][n][k] if mode == "all" else extra["adaptation"][n][k][mode]
                )
                totals = defaultdict(Counter)
                for i, v in enumerate(d.targets):
                    if mode != "all" and d.cal[i]:
                        continue
                    for family, w in families[v, d.y[i]].items():
                        totals[family][d.keys[i], bool(p[i] >= metric["threshold"])] += w
                report = {}
                for name, counts in totals.items():
                    groups = defaultdict(Counter)
                    for (key, flag), w in counts.items():
                        groups[key][flag] += w
                    flagged = sum(g[True] for g in groups.values())
                    report[name] = {
                        "rows": sum(counts.values()),
                        "groups": len(groups),
                        "flagged": flagged,
                        "row_rate": flagged / sum(counts.values()),
                        "group_rate": float(
                            np.mean([g[True] / sum(g.values()) for g in groups.values()])
                        ),
                    }
                normal = "Valid" if n == "ECML" else "normal"
                if (
                    sum(row["flagged"] for name, row in report.items() if name != normal)
                    != metric["tp"]
                    or report[normal]["flagged"] != metric["fp"]
                ):
                    raise ValueError("Slice does not reconcile with the study.")
                result[n][mode][k] = report
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sih", type=Path)
    args = parser.parse_args()
    (ROOT / "docs/transfer-slices.json").write_text(
        json.dumps(study(args.sih), indent=2) + "\n", encoding="utf8"
    )
