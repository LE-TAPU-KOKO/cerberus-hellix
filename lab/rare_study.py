"""Compare methods on the same unseen half. No evaluation feedback reaches query selection."""

import json
from collections import Counter

import numpy as np
from sklearn.metrics import average_precision_score

from hellix.rare import MODES, Screen, encoder, split
from lab.rare_data import ORDER, ROOT, batches, verify_data

RUNS = 20
BUDGETS = (8, 16, 32)


def tie_weights(rank, k=20):
    """Exact inclusion probabilities under a uniform shuffle of boundary ties."""
    boundary = np.partition(rank, -k)[-k]
    above = rank > boundary
    tied = rank == boundary
    return above.astype(float) + tied * ((k - int(above.sum())) / int(tied.sum()))


def evaluate(scores, truth, tags, groups, seed):
    top = np.argsort(-scores.rank, kind="stable")[:20]
    hits = int(truth[top].sum())
    w = tie_weights(scores.rank)
    expected = float(w @ truth)
    family_expected = [
        w[(tags == k) & (truth == 1)].sum() / n
        for k, n in groups.items()
        if 1 <= n <= 20 and k not in ("mixed", "untyped")
    ]
    bag = Counter(tags[top][truth[top] == 1])
    rare = [bag[k] / n for k, n in groups.items() if 1 <= n <= 20 and k not in ("mixed", "untyped")]
    frame = scores.frame
    draw = frame.draw(32, seed)
    audit = {i: bool(truth[i]) for i in draw.targeted}
    gate = frame.assess(32, seed, audit)
    released = [i for i in frame.candidates if i not in audit] if gate["release"] else []
    bad = sum(not truth[i] for i in released)
    return {
        "ap": float(average_precision_score(truth, scores.rank)) if truth.sum() else None,
        "expected_hits": expected,
        "expected_false": 20 - expected,
        "expected_recall": expected / truth.sum() if truth.sum() else None,
        "expected_rare": float(np.mean(family_expected)) if family_expected else None,
        "top_hits": hits,
        "top_false": 20 - hits,
        "recall": float(hits / truth.sum()) if truth.sum() else None,
        "rare_recall": float(np.mean(rare)) if rare else None,
        "audit_labels": len(audit),
        "reviews": len(released),
        "false_reviews": bad,
        "deferred": len(truth) - len(audit) - len(released),
        "issued": int(bool(released)),
        "unsafe": int(bad * 100 > 15 * len(released)),
        "candidates": len(frame.candidates),
        "flagged": int(bool(gate["flags"])),
    }


def summarize(history):
    return {
        k: round(float(np.mean([x[k] for x in history])), 7) if history[0][k] is not None else None
        for k in history[0]
    }


def experiment(key, kind, X, y, tags, runs=RUNS, budgets=BUDGETS):
    pool, test = split(len(X), f"{key}/split/20")
    groups = dict(Counter(str(t) for t in tags[test][y[test] == 1]))
    info = {
        "n": len(X),
        "pool": len(pool),
        "pool_positive": int(y[pool].sum()),
        "test": len(test),
        "positive": int(y[test].sum()),
        "families": groups,
        "methods": {},
    }
    histories = {}
    for mode in MODES:
        screen = Screen.build(X, pool, test, mode)
        histories[mode] = {b: [] for b in budgets}
        for run in range(runs):
            seed = f"{key}/{kind}/{run}/query"
            labels = {}
            for _ in range(max(budgets) // 4):
                request = screen.query(seed, labels)
                assert len(set(request)) == 4 and not labels.keys() & set(request)
                labels.update({i: bool(y[i]) for i in request})
                if len(labels) not in budgets:
                    continue
                score = screen.score(labels)
                metrics = evaluate(score, y[test], tags[test], groups, f"{key}/{kind}/{run}/audit")
                metrics.update(
                    found=int(any(labels.values())), labeled_positive=sum(labels.values())
                )
                histories[mode][len(labels)].append(metrics)
        info["methods"][mode] = {str(b): summarize(rows) for b, rows in histories[mode].items()}
    info["paired"] = {}
    for b in budgets:
        info["paired"][str(b)] = {}
        for base in MODES[:-1]:
            pairs = list(zip(histories["active"][b], histories[base][b], strict=True))
            info["paired"][str(b)][base] = {
                name: {
                    "wins": sum(a[name] > p[name] for a, p in pairs),
                    "losses": sum(a[name] < p[name] for a, p in pairs),
                }
                for name in ("top_hits", "expected_hits", "found", "ap")
                if pairs[0][0][name] is not None
            }
    return info


def main():
    verify_data()
    results = {"runs": RUNS, "encoder": encoder()[0], "targets": {}}
    for key in ORDER:
        results["targets"][key] = {}
        for name, X, y, f in batches(key):
            item = experiment(key, name, X, y, f)
            results["targets"][key][name] = item
            print(
                key,
                name,
                item["positive"],
                [item["methods"][k]["16"]["expected_hits"] for k in MODES],
                flush=True,
            )
    (ROOT / "docs/rare-results.json").write_bytes(
        (json.dumps(results, indent=2, allow_nan=False) + "\n").encode()
    )


if __name__ == "__main__":
    main()
