"""Label-blind adaptation. Run only as a secondary study with no promotion path."""

import json
from collections import Counter, defaultdict
from itertools import groupby

import numpy as np

from hellix.behavior import Timeline
from hellix.local_history import LocalHistory
from lab.behavior import ROOT, lanl, metrics, rba


def evaluate(source):
    model = LocalHistory()
    timeline = Timeline()
    stats = Counter()
    scores = defaultdict(Counter)
    for second, rows in groupby(source(stats), key=lambda x: x[0]):
        batch = defaultdict(set)
        labels = defaultdict(int)
        for _, actor, device, bits in rows:
            batch[actor].add(device)
            labels[actor] |= bits & 1
        for actor, _, values, limits in model.advance(second, batch, timeline):
            for method, value in values.items():
                limit = limits[method]
                scores[method][
                    labels[actor], value, limit is not None and value > limit, limit is None
                ] += 1
    report = {}
    for name, hist in scores.items():
        y, score, flags, waiting = np.array(list(hist)).T
        w = np.array(list(hist.values()))
        row = metrics(y, w, flags, 0.5)
        row["ap"] = metrics(y, w, score, 0)["ap"]
        row["waiting"] = int(w @ waiting)
        row["marked_while_waiting"] = int(w @ (waiting * y))
        report[name] = row
    return report


if __name__ == "__main__":
    report = {site: evaluate(src) for site, src in [("lanl", lanl), ("rba", rba)]}
    print(json.dumps(report, indent=2))
    (ROOT / "docs/behavior-online.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
