"""Frozen cross-corpus mail replay. Only aggregate metrics leave the ignored cache."""

import csv
import json
import re
from hashlib import sha256
from io import TextIOWrapper
from zipfile import ZipFile

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from hellix import adaptive, calibration
from lab.adaptive_public import score
from lab.resolution_data import ROOT, verified


def corpus(name, seen):
    csv.field_size_limit(12_000_000)
    records = {}
    counts = {"raw": 0, "invalid": 0, "short": 0, "prior": 0, "repeat": 0}

    def messages():
        if name == "YouTube":
            with ZipFile(verified(name)) as z:
                for item in sorted(z.namelist()):
                    if item.startswith("Youtube") and item.endswith(".csv"):
                        with z.open(item) as data:
                            for r in csv.DictReader(
                                TextIOWrapper(data, encoding="utf-8-sig", newline="")
                            ):
                                yield {"body": r["CONTENT"], "label": r["CLASS"]}
        else:
            with verified(name).open(encoding="utf-8-sig", newline="") as f:
                yield from csv.DictReader(f)

    for r in messages():
        counts["raw"] += 1
        if None in r or r["label"] not in ("0", "1") or not isinstance(r["body"], str):
            counts["invalid"] += 1
            continue
        body = re.sub(r"(?:https?://|www\.)\S+", " link ", r["body"][:12000].lower())
        body = " ".join(re.findall("[a-z]+|0", re.sub("[0-9]+", "0", body)))[:1200]
        if len(body) < 30:
            counts["short"] += 1
            continue
        key = sha256(body[:180].encode()).digest()
        if key in seen:
            counts["prior"] += 1
        elif key in records:
            counts["repeat"] += 1
        else:
            records[key] = (body, r["label"] == "1")
    seen.update(records)
    counts["kept"] = len(records)
    return [records[k] for k in sorted(records)], counts


def train(data, chars, width):
    vec = TfidfVectorizer(
        analyzer="char_wb" if chars else "word",
        ngram_range=(3, 4) if chars else (1, 2),
        min_df=3,
        max_features=35000,
        sublinear_tf=True,
    )
    model = make_pipeline(
        vec, LogisticRegression(C=4, solver="liblinear", random_state=18, max_iter=250)
    )
    model.fit([text[:width] for text, y in data], [y for text, y in data])
    return model, width


def predict(models, data):
    cols = []
    for model, width in models:
        probs = model.predict_proba([text[:width] for text, y in data])[:, 1]
        cols.append([(bool(x >= 0.5), int(100 * max(x, 1 - x))) for x in probs])
    return list(zip(*cols, strict=True))


def pair(votes, flip=0):
    a, b = votes[-2:]
    x, y = a[0] ^ (flip >= 1), b[0] ^ (flip == 2)
    return (x if x == y else None, min(a[1], b[1]))


def fit_panel(votes, data):
    return calibration.calibrate((*pair(v), row[1]) for v, row in zip(votes, data, strict=True))


def evaluate(data, pred, profiles, flip):
    result = {}
    hist = adaptive.History()
    ids = (0, 1, 2)
    saved = []
    watches = [calibration.Monitor(profiles["local"]) for _ in range(3)]
    paired = {
        k: {
            "recovered_correct": 0,
            "recovered_wrong": 0,
            "retracted_correct": 0,
            "corrected_errors": 0,
        }
        for k in profiles
    }
    for i, (row, signals) in enumerate(zip(data, pred, strict=True)):
        truth = row[1]
        votes = tuple(v[0] ^ (flip and j < 2) for j, v in enumerate(signals[:3]))
        if i >= 4 and i % 4 == 0:
            hist.update(ids, *saved[i - 4])
        saved.append((votes, truth))
        expected = "review" if truth else "supported"
        for name, h in (("cold", adaptive.History()), ("sparse", hist)):
            check = adaptive.run(tuple(h.source(j) for j in ids), votes.__getitem__)
            score(result, name, truth, check["decision"], len(check["path"]), check["read_cost"])
        baseline = check["decision"]
        score(result, "defer", truth, "undecided", 0, 0)
        a, s = pair(signals)
        score(
            result,
            "agreement",
            truth,
            "undecided" if a is None else "review" if a else "supported",
            2,
            0.2,
        )
        for name, p in profiles.items():
            decision, _ = calibration.decide(p, a, s)
            enabled = any(rule["chosen"] for rule in p["rules"].values())
            score(result, name, truth, decision, 2 if enabled else 0, 0.2 if enabled else 0)
            if baseline == "undecided" and decision != "undecided":
                paired[name][
                    "recovered_correct" if decision == expected else "recovered_wrong"
                ] += 1
            elif baseline == expected and decision != expected:
                paired[name]["retracted_correct"] += 1
            elif baseline not in ("undecided", expected) and decision == expected:
                paired[name]["corrected_errors"] += 1
        for n in (1, 2):
            decision, _ = calibration.decide(profiles["local"], *pair(signals, n))
            enabled = any(rule["chosen"] for rule in profiles["local"]["rules"].values())
            score(
                result,
                f"bad_reserve_{n}",
                truth,
                decision,
                2 if enabled else 0,
                0.2 if enabled else 0,
            )
        for j, watch in enumerate(watches):
            if i >= 4 and i % 4 == 0:
                watch.update(*pair(pred[i - 4], j), data[i - 4][1])
            decision, _ = watch.assess(*pair(signals, j))
            reads = len(check["path"])
            extra = 2 if baseline == "undecided" and reads <= 1 and watch.review_enabled() else 0
            final = "review" if extra and decision == "review" else baseline
            score(
                result,
                f"recheck_{j}",
                truth,
                final,
                reads + extra,
                check["read_cost"] + 0.1 * extra,
            )
            score(
                result,
                f"guard_{j}",
                truth,
                decision,
                2 if watch.enabled() else 0,
                0.2 if watch.enabled() else 0,
            )
    return {"results": result, "paired": paired, "alarms": [w.state for w in watches]}


def study():
    seen = set()
    sources = {}
    en, sources["Enron"] = corpus("Enron", seen)
    tr, sources["TREC_06"] = corpus("TREC_06", seen)
    models = [
        train(en[1000:5000], False, 220),
        train(en[5000:9000], True, 220),
        train(en[9000:13000], False, 600),
        train(en[13000:25000], False, 1200),
        train(tr[1000:13000], True, 1200),
    ]
    reference = en[:1000] + tr[:1000]
    pooled = fit_panel(predict(models[-2:], reference), reference)
    targets = {}
    for name in ("Ling", "SpamAssasin", "CEAS_08", "YouTube", "TREC_07"):
        rows, sources[name] = corpus(name, seen)
        m = min(2048, len(rows) * 2 // 5)
        audit, test = rows[:m], rows[m : m + 10000]
        candidates = predict(models[-2:], audit)
        profiles = {
            "pooled": pooled,
            "local": fit_panel(candidates, audit),
            "small": fit_panel(candidates[:64], audit[:64]),
        }
        pred = predict(models, test)
        targets[name] = {
            "calibration": profiles,
            "n": len(test),
            "positive": sum(y for _, y in test),
            "original": evaluate(test, pred, profiles, False),
            "reversal": evaluate(test, pred, profiles, True),
        }
        print(name, len(test), flush=True)
    return {"sources": sources, "targets": targets}


if __name__ == "__main__":
    data = study()
    (ROOT / "docs/resolution-public.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )
