"""Unseen signed networks and static reviewer graphs. No target refitting or label propagation."""

import csv
import gzip
import hashlib
import io
import json
import math
import zipfile
from collections import Counter, defaultdict
from datetime import UTC, datetime
from itertools import groupby

import numpy as np
from scipy.io import loadmat
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from lab.context_eval import metrics
from lab.coordination_data import ROOT, verified


def interactions(site):
    rows = []
    excluded = 0
    with gzip.open(
        verified(site + (".txt.gz" if site == "wiki" else ".csv.gz")), "rt", encoding="utf8"
    ) as f:

        def read():
            if site != "wiki":
                yield from csv.reader(f)
                return
            fields = {}
            for line in f:
                if line.startswith("SRC:"):
                    fields = {}
                if line[:4] in ("SRC:", "TGT:", "VOT:", "DAT:"):
                    fields[line[:3]] = line[4:].strip()
                if line.startswith("DAT:"):
                    yield tuple(fields.get(k, "") for k in ("SRC", "TGT", "VOT", "DAT"))

        for u, v, weight, stamp in read():
            try:
                t = (
                    datetime.strptime(stamp, "%H:%M, %d %B %Y").replace(tzinfo=UTC).timestamp()
                    if site == "wiki"
                    else float(stamp)
                )
                w = int(weight)
                if not w or not math.isfinite(t) or not u or not v or u == v:
                    raise ValueError
            except ValueError:
                excluded += 1
                continue
            rows.append((t, u, v, 1 if w > 0 else -1))
    return sorted(rows), excluded


def temporal(rows, blind=False):
    """Never use current or tied observations. One latest signed vote per directed pair."""
    outgoing = defaultdict(dict)
    incoming = defaultdict(dict)
    in_sum = Counter()
    out_sum = Counter()
    features = []
    for _, group in groupby(rows, key=lambda e: e[0]):
        batch = list(group)
        for _, u, v, _ in batch:
            sent = outgoing[u]
            received = incoming[v]
            paths = sent.keys() & received.keys()
            agreement = sum(sent[p] * received[p] for p in paths)
            rev = outgoing[v].get(u)
            features.append(
                (
                    math.log1p(len(received)),
                    in_sum[v] / (len(received) + 3),
                    math.log1p(len(sent)),
                    out_sum[u] / (len(sent) + 3),
                    math.log1p(len(incoming[u])),
                    math.log1p(len(outgoing[v])),
                    int(rev is not None),
                    rev or 0,
                    math.log1p(len(paths)),
                    agreement / (len(paths) + 2),
                    int(v in sent),
                    sent.get(v, 0),
                )
            )
        # Collapse conflicting tied votes for an identical pair to an unsigned edge.
        changes = {}
        for _, u, v, w in batch:
            key = (u, v)
            changes[key] = 0 if blind or changes.get(key, w) != w else w
        for (u, v), w in changes.items():
            diff = w - outgoing[u].get(v, 0)
            in_sum[v] += diff
            out_sum[u] += diff
            outgoing[u][v] = incoming[v][u] = w
    return np.asarray(features)


def fit(x, y, train, cal):
    classifier = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", random_state=13, max_iter=1000),
    )
    classifier.fit(x[train], y[train])

    def predict(values):
        return classifier.predict_proba(values)[:, 1]

    threshold = float(np.quantile(predict(x[cal & (y == 0)]), 0.99, method="higher"))
    return predict, threshold


def cohorts(x, y, pred, cut, eligible):
    scores = pred(x)
    masks = {"all": eligible, "first": eligible & (x[:, 0] == 0)}
    if x.shape[1] > 2:
        masks["both"] = masks["first"] & (x[:, [2, 4, 5]] == 0).all(axis=1)
    return {k: metrics(y[i], scores[i], scores[i] > cut) for k, i in masks.items()}


def ratings():
    result = {}
    for site in ("otc", "alpha", "wiki"):
        rows, excluded = interactions(site)
        x = temporal(rows)
        y = np.array([int(r[3] < 0) for r in rows])
        mask = np.ones(len(rows), dtype=bool)
        if site == "otc":
            t = np.array([r[0] for r in rows])
            a, b = t[len(t) * 3 // 5], t[len(t) * 4 // 5]
            train, cal, mask = t < a, (t >= a) & (t < b), t >= b
            baseline, low = fit(x[:, :2], y, train, cal)
            model, cut = fit(x, y, train, cal)
            result["fit"] = {
                "train": int(train.sum()),
                "calibration": int(cal.sum()),
                "simple": low,
                "graph": cut,
            }
        result[site] = {
            "excluded": excluded,
            "retained": len(rows),
            "recipient": cohorts(x[:, :2], y, baseline, low, mask),
            "graph": cohorts(x, y, model, cut, mask),
        }
        if site != "otc":
            result[site]["blind"] = cohorts(temporal(rows, blind=True), y, model, cut, mask)
        print(site, len(rows), flush=True)
    return result


def structural(site):
    with zipfile.ZipFile(verified(site + ".zip")) as z:
        entry = z.getinfo("Amazon.mat" if site == "amazon" else "YelpChi.mat")
        if entry.file_size > 250_000_000:
            raise ValueError("Unexpected size")
        obj = loadmat(io.BytesIO(z.read(entry)), spmatrix=True)

    def graph(name):
        g = obj.pop(name).tocsr().astype(bool)
        g.setdiag(False)
        g.eliminate_zeros()
        return g

    union = graph("homo")
    degree = np.asarray(union.sum(axis=1)).ravel()
    logd = np.log1p(degree)
    neighbors = union @ logd / np.maximum(degree, 1)
    layers = np.sort(
        np.array([graph(k).getnnz(axis=1) for k in list(obj) if k.startswith("net_")]).T, axis=1
    )
    if layers.shape[1] != 3:
        raise ValueError("Expected three relation types")
    overlap = layers.sum(axis=1) / np.maximum(1, degree)
    x = np.column_stack((logd, neighbors, logd - neighbors, np.log1p(layers), overlap))
    y = obj["label"].ravel().astype(int)
    start = 3305 if site == "amazon" else 0
    return x[start:], y[start:]


def reviews():
    src, labels = structural("yelp")
    test, y = structural("amazon")
    groups = np.array(
        [
            int.from_bytes(hashlib.sha256(str(k).encode()).digest(), "big") % 5
            for k in range(len(src))
        ]
    )
    result = {"train": int((groups < 3).sum()), "calibration": int((groups == 3).sum())}
    for name, dim in (("degree", 1), ("graph", src.shape[1])):
        predict, cut = fit(src[:, :dim], labels, groups < 3, groups == 3)
        result[name] = {"cutoff": cut}
        for site, x, t in (("yelp", src[groups == 4], labels[groups == 4]), ("amazon", test, y)):
            s = predict(x[:, :dim])
            result[name][site] = metrics(t, s, s > cut)
    return result


if __name__ == "__main__":
    data = {"ratings": ratings(), "reviews": reviews()}
    (ROOT / "docs/coordination-public.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
