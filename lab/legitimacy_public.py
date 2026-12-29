"""Frozen cross-publication diagnostics. No trained parameters or raw records go into Studio."""

import csv
import hashlib
import io
import json
import math
import zipfile
from collections import defaultdict
from contextlib import contextmanager

import numpy as np
from openpyxl import load_workbook
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from hellix.deception import caution, cues, normalize
from lab.context_eval import metrics
from lab.legitimacy_data import ROOT, verified


@contextmanager
def table(name, member):
    with zipfile.ZipFile(verified(name)) as z:
        if z.getinfo(member).file_size > 120_000_000:
            raise ValueError("Unexpected table size")
        with z.open(member) as f, io.TextIOWrapper(f, encoding="utf-8-sig", newline="") as s:
            yield s


def features(count, estimate, bids):
    vals = [float(v) for v in bids if v is not None and v != "" and 0 < float(v) < math.inf]
    n = float(count)
    expected = float(estimate)
    if not vals or not 0 < n < math.inf or not 0 < expected < math.inf:
        raise ValueError("Missing estimate or bids")
    low, high = min(vals), max(vals)
    return (math.log1p(n), low / expected, high / expected, (high - low) / low)


def auctions():
    source = {}
    with table("ukraine.zip", "prozorro/mdp_dataset.csv") as f:
        total = 0
        for r in csv.DictReader(f):
            total += 1
            key = r["tender_id"]
            if key in source:
                raise ValueError("Duplicate tender")
            try:
                x = features(r["n_bids"], r["tender_value"], [r["min_real_bid"], r["max_real_bid"]])
            except ValueError:
                continue
            source[key] = (x, int(float(r["any_sanctioned"])))
    grouped = defaultdict(list)
    with verified("korea.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            grouped[row["bid_notice_id"]].append(row)
    target = {}
    for key, rows in grouped.items():
        fields = ("num_bidders", "estimated_price", "bid_rigging_label")
        signature = {tuple(r[k] for k in fields) for r in rows}
        if not key or len(signature) != 1:
            continue
        n, p, y = signature.pop()
        bids = [
            r[k]
            for r in rows
            for k in ("Bid_Price_(1st_rank_Bidder)", "Bid_Price_(Competing_Bidder)")
        ]
        try:
            x = features(n, p, bids)
        except ValueError:
            continue
        target[key] = (x, int(float(y)))
    workbook = load_workbook(verified("brazil.xlsx"), read_only=True, data_only=True)
    stress = []
    try:
        for row in workbook["Paving"].iter_rows(min_row=2, values_only=True):
            if all(x is None for x in row):
                continue
            stress.append(features(row[3], row[2], row[4:]))
    finally:
        workbook.close()
    return source, target, stress, {"source_raw": total, "target_notices": len(grouped)}


def deduplicate(pairs, known=()):
    labels = defaultdict(set)
    n = 0
    for text, y in pairs:
        n += 1
        key = normalize(text)
        if key:
            labels[key].add(y)
    return {k: (k, next(iter(v))) for k, v in labels.items() if len(v) == 1 and k not in known}, n


def messages():
    with table("sms.zip", "SMSSpamCollection") as f:
        src, n = deduplicate(
            (text, int(label == "spam"))
            for label, text in (r.split("\t", 1) for r in f if r.strip())
        )
    with table("offers.zip", "fake_job_postings.csv") as f:
        target, m = deduplicate(
            (
                (r["title"] + " " + r["description"], int(r["fraudulent"]))
                for r in csv.DictReader(f)
            ),
            src,
        )
    return src, target, [], {"source_raw": n, "target_raw": m}


def structure(text):
    import re

    tokens = text.split()
    return (
        math.log1p(len(text)),
        math.log1p(len(tokens)),
        sum(x.isdigit() for x in text) / len(text),
        len(set(tokens)) / len(tokens),
        max((len(s) for s in re.findall(r"\d+", text)), default=0),
        sum(map(len, tokens)) / len(tokens),
    )


def bucket(k):
    return int.from_bytes(hashlib.sha256(k.encode()).digest(), "big") % 5


def evaluate(source, target, stress, counts, *, language=False):
    groups = [
        [v for k, v in source.items() if bucket(k) in mask] for mask in ((0, 1, 2), (3,), (4,))
    ]
    feature = (
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        if language
        else StandardScaler()
    )

    def xy(rows):
        x, y = zip(*rows, strict=True)
        if not set(y) <= {0, 1}:
            raise ValueError("Nonbinary labels")
        return x, np.asarray(y)

    train, cal, hold = groups
    x, y = xy(train)
    model = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=12).fit(
        feature.fit_transform(x), y
    )

    def predict(values):
        return model.predict_proba(feature.transform(values))[:, 1]

    cx, cy = xy(cal)
    threshold = float(np.quantile(predict(cx)[cy == 0], 0.99, method="higher"))
    result = {**counts, "train": len(train), "calibrate": len(cal), "threshold": threshold}
    datasets = {"source": hold, "target": list(target.values())}
    if language:
        with verified("moz.csv").open(encoding="utf-8-sig", newline="") as f:
            moz, result["moz_raw"] = deduplicate(
                (
                    (r["text"], {"Smishing": 1, "Legitimate": 0}[r["label"]])
                    for r in csv.DictReader(f)
                ),
                source,
            )
        datasets["moz"] = list(moz.values())
        scaler = StandardScaler()
        second = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=12).fit(
            scaler.fit_transform([structure(t) for t in x]), y
        )

        def shape(values):
            return second.predict_proba(scaler.transform([structure(t) for t in values]))[:, 1]

        cutoff = float(np.quantile(shape(cx)[cy == 0], 0.99, method="higher"))
        result["structure_cutoff"] = cutoff
    for name, rows in datasets.items():
        tx, ty = xy(rows)
        s = predict(tx)
        result[name] = {
            "prior": metrics(ty, np.full(len(ty), y.mean()), np.zeros(len(ty), dtype=bool)),
            "model": metrics(ty, s, s > threshold),
        }
        if language:
            scores = shape(tx)
            result[name]["structure"] = metrics(ty, scores, scores > cutoff)
            flags = np.array([caution(cues(v)) for v in tx])
            result[name]["caution"] = metrics(ty, flags.astype(float), flags)
    if stress:
        result["unlabelled"] = {"n": len(stress), "flags": int((predict(stress) > threshold).sum())}
    return result


if __name__ == "__main__":
    result = {
        "procurement": evaluate(*auctions()),
        "communication": evaluate(*messages(), language=True),
    }
    print(json.dumps(result))
    (ROOT / "docs/legitimacy-public.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
