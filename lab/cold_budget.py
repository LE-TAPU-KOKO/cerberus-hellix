"""Retrospective diagnostic. Never export a selected cutoff or change a fitted model."""

import json
from collections import Counter

import numpy as np

from hellix.inductive import backoff, encode, load, run
from lab.cold_context import FILES, data, population
from lab.inductive_eval import AUTH, ROOT, dataset


def ceiling(scores, groups, truth):
    """Most marks reachable with a single descending-score cutoff. Keep ties intact."""
    cold = groups > 0
    active = groups == 1
    if not np.isin(truth[cold], [0, 1]).all() or not np.isfinite(scores[active]).all():
        raise ValueError("Requires labeled events and finite eligible scores")
    positives = int(truth[cold].sum())
    background = int(cold.sum()) - positives
    budget = background // 100
    index = np.flatnonzero(active)
    order = index[np.argsort(-scores[index])]
    end = np.flatnonzero(np.diff(scores[order], append=-np.inf))
    marks = np.cumsum(truth[order])[end]
    allowed = end + 1 - marks <= budget
    found = int(marks[allowed].max(initial=0))
    return {
        "marked": positives,
        "background": background,
        "budget": budget,
        "scorable_marks": int(truth[active].sum()),
        "reachable": found,
        "recall_ceiling": found / positives if positives and background else None,
    }


def audit():
    w, cut = load()
    result = {}
    for site in AUTH:
        events = sorted(dataset(site, Counter()), key=lambda row: row[0])
        x, y, t, truth = encode(events)
        del events
        result[site] = {}
        for online, label in [(False, "graph"), (True, "continual")]:
            scores, _, groups, _, _ = run(x, y, t, w, cut, adapt=online, local=online)
            result[site][label] = ceiling(scores, groups, truth)
        del x, y, t
    for site in FILES:
        entries = sorted(data(site), key=lambda row: row[0])
        truth = np.array([r[-1] for r in entries])
        rows = [r[:-1] for r in entries]
        result[site] = {}
        for online, label in [(False, "backoff"), (True, "continual_backoff")]:
            pairs = list(backoff(rows, w, cut, online))
            scores, _, groups = map(np.asarray, zip(*(p[1] for p in pairs), strict=True))
            result[site][label] = ceiling(scores, groups, truth)
        result[site]["population"] = ceiling(population(rows), (groups > 0).astype(int), truth)
    return result


if __name__ == "__main__":
    doc = json.dumps(audit(), indent=2, allow_nan=False)
    print(doc)
    (ROOT / "docs/cold-budget.json").write_text(doc + "\n", encoding="utf8")
