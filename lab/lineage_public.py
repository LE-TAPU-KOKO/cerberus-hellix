"""Frozen coalition transfer and independent-source counting on human judgments."""

import csv
import hashlib
import io
import json
from collections import defaultdict
from itertools import combinations
from zipfile import ZipFile

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from lab.context_eval import metrics
from lab.lineage_data import ROOT, verified


def read(archive, path):
    with archive.open(path) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf8"))


def hashed(s):
    return int.from_bytes(hashlib.sha256(s.encode()).digest(), "big")


def number(s):
    try:
        v = float(s)
    except ValueError:
        return np.nan
    return v if np.isfinite(v) else np.nan


def sample(country):
    with ZipFile(verified("coalitions.zip")) as z:
        raw = list(read(z, country + "data.csv"))
    rows = [r for r in raw if r["cartelperiod"] in ("0", "1")]
    fields = ["mean3cvbid"] + sorted(
        k
        for k in rows[0]
        if k.startswith(("min3", "max3", "mean3", "median3")) and k != "mean3cvbid"
    )
    assert len(fields) == 36
    x = np.array([[number(r[k]) for k in fields] for r in rows])
    y = np.array([int(r["cartelperiod"]) for r in rows])
    ids = [r["idfirm_"] for r in rows]
    return (
        x,
        y,
        np.array([number(r["number_project"]) <= 5 for r in rows]),
        np.array([hashed(i) % 5 for i in ids]),
        {"excluded": len(raw) - len(y), "identifiers": len(set(ids)), "fields": fields},
    )


def coalitions():
    x, y, small, split, meta = sample("Swiss")
    data = {"train": int(sum(split < 3)), "calibration": int(sum(split == 3)), "Swiss": meta}
    models = {}
    for name, k in (("dispersion", 1), ("linear", 36), ("forest", 36)):
        estimator = (
            RandomForestClassifier(
                n_estimators=300,
                min_samples_leaf=5,
                class_weight="balanced",
                random_state=14,
                n_jobs=2,
            )
            if name == "forest"
            else make_pipeline(
                StandardScaler(),
                LogisticRegression(class_weight="balanced", random_state=14, max_iter=2000),
            )
        )
        model = make_pipeline(SimpleImputer(strategy="median"), estimator)
        model.fit(x[split < 3, :k], y[split < 3])
        cut = float(
            np.quantile(
                model.predict_proba(x[(split == 3) & (y == 0), :k])[:, 1], 0.99, method="higher"
            )
        )
        models[name] = (model, cut, k)
    data["thresholds"] = {name: m[1] for name, m in models.items()}
    for country in ("Swiss", "Japanese", "Italian"):
        if country == "Swiss":
            x, y, small = x[split == 4], y[split == 4], small[split == 4]
        else:
            x, y, small, _, info = sample(country)
            assert info["fields"] == meta["fields"]
            data[country] = info
        for name, (model, cut, k) in models.items():
            scores = model.predict_proba(x[:, :k])[:, 1]
            data[country][name] = {
                key: metrics(y[i], scores[i], scores[i] > cut)
                for key, i in (("all", np.ones(len(y), dtype=bool)), ("sparse", small))
            }
    return data


def crowd():
    with ZipFile(verified("relevance.zip")) as z:
        gold = {r["task"]: int(r["label"]) for r in read(z, "relevance-2/gt.csv")}
        workers = defaultdict(lambda: defaultdict(set))
        for r in read(z, "relevance-2/crowd_labels.csv"):
            if r["task"] in gold:
                workers[r["task"]][r["performer"]].add(int(r["label"]))
    votes = []
    truth = []
    for task, expected in gold.items():
        ids = sorted(
            (i for i, v in workers[task].items() if len(v) == 1),
            key=lambda i: hashed(task + "/" + i),
        )
        if len(ids) >= 5:
            votes.append([next(iter(workers[task][i])) for i in ids[:5]])
            truth.append(expected)
    x = np.asarray(votes)
    y = np.asarray(truth)
    assert set(np.unique(x)) == {0, 1} and set(np.unique(y)) == {0, 1}
    base = x.sum(axis=1) >= 3
    unanimous = (x == y[:, None]).all(axis=1)
    results = {
        "tasks": len(y),
        "excluded": len(gold) - len(y),
        "unanimous_correct": int(unanimous.sum()),
    }

    def record(key, answers):
        results[key] = {
            "trials": answers.size,
            "errors": int((answers != y).sum()),
            "flips": int((answers != base).sum()),
            "errors_after_unanimity": int((answers[:, unanimous] != y[unanimous]).sum()),
        }

    record("baseline", base[None, :])
    for mode in ("naive", "grouped"):
        outcomes = []
        for i in range(5):
            origins = [*range(5), *([i] * 5)]
            if mode == "grouped":
                origins = list(dict.fromkeys(origins))
            outcomes.append(x[:, origins].sum(axis=1) > len(origins) / 2)
        record(mode, np.asarray(outcomes))
    for n in (1, 2):
        record(
            "invert" + str(n),
            np.asarray(
                [
                    np.logical_xor(x, np.isin(np.arange(5), subset)).sum(axis=1) >= 3
                    for subset in combinations(range(5), n)
                ]
            ),
        )
    return results


if __name__ == "__main__":
    report = {"coalitions": coalitions(), "crowd": crowd()}
    (ROOT / "docs/lineage-public.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
