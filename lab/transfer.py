"""Protocol v1. Run offline on pinned request corpora, emitting aggregate diagnostics only."""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

import lightgbm as lgb
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

from hellix.shape import summarize, vector
from lab.audit import digest, rows

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".hellix/corpora"
OUTPUT = ROOT / ".hellix/models/transfer-v1"
DEV = ("SIH-1", "SIH-2", "CSIC")
EXTERNAL = ("ECML", "WordPress")
HASH = HashingVectorizer(
    analyzer="char", ngram_range=(2, 5), n_features=65536, alternate_sign=False, lowercase=False
)
WP_LABELS = {"sqli", "normal", "xss", "bruteforce", "fileinclusion-ldf", "rce"}
NAMES = ("single", "pooled", "syntax", "agreement")


def target(value):
    if not isinstance(value, str) or len(value) > 8192:
        return None
    value = value.split("#", 1)[0]
    if value.lower().startswith(("http://", "https://")):
        try:
            u = urlsplit(value)
        except ValueError:
            return None
        value = u.path + ("?" + u.query if u.query else "")
    return value if value.startswith("/") else None


def normalize(value):
    return unicodedata.normalize("NFKC", unquote(value.replace("+", " "))).casefold()


def group(value):
    return hashlib.sha256(normalize(value).encode()).digest()


def syntax(value):
    return re.sub(
        r"[^\W\d_]+|\d+|\s+",
        lambda m: "A" if m[0][0].isalpha() else ("D" if m[0][0].isdigit() else " "),
        normalize(value),
    )


def files(old):
    return {
        "SIH-1": [old / "TRAIN_READY_DATASET.csv"],
        "SIH-2": [old / "NEW.csv"],
        "CSIC": [
            DATA / p
            for p in (
                "normalTrafficTraining.txt",
                "normalTrafficTest.txt",
                "anomalousTrafficTest.txt",
            )
        ],
        "ECML": [DATA / "xml_train.txt", DATA / "xml_test.txt"],
        "WordPress": [DATA / "wp.xlsx"],
    }


def examples(name, paths, *, families=False):
    for p in paths:
        if name.startswith("SIH"):
            for r in rows(p):
                yield r["full_url"], int(r["label"])
        elif name == "WordPress":
            import openpyxl

            book = openpyxl.load_workbook(p, read_only=True, data_only=True, keep_links=False)
            sheet = book.active.iter_rows(values_only=True)
            head = next(sheet)
            index, label = head.index("request_line_url"), head.index("label")
            for row in sheet:
                kind = str(row[label]).strip().casefold()
                if kind not in WP_LABELS:
                    raise ValueError("Unexpected WordPress label")
                yield row[index], kind if families else int(kind != "normal")
            book.close()
        elif name == "ECML":
            for block in re.split(rb"(?m)^Start - Id:", p.read_bytes())[1:]:
                m = re.search(rb"(?m)^class: *([^\r\n]+)\r?\n[A-Z]+ (.*?) HTTP/[^\r\n]+", block)
                if not m:
                    yield None, None if families else 0
                else:
                    label = m[1].strip().decode("latin1")
                    yield m[2].decode("latin1"), label if families else int(label != "Valid")
        else:
            for line in p.read_bytes().splitlines():
                if re.match(rb"^[A-Z]+ ", line):
                    m = re.fullmatch(rb"[A-Z]+ (.*?) HTTP/1\.[01]", line)
                    yield m[1].decode("latin1") if m else None, int(p.name.startswith("anomalous"))


class Domain:
    def __init__(self, name, source, exclude):
        counts = Counter()
        rejected = seen = 0
        for val, y in source:
            v = target(val)
            if v is None:
                rejected += 1
            elif group(v) in exclude:
                seen += 1
            else:
                counts[v, y] += 1
        self.name = name
        self.keys = [group(v) for v, _ in counts]
        self.cal = np.array([int.from_bytes(k[:8], "big") % 5 == 0 for k in self.keys])
        self.x = np.array([vector(summarize(v)) for v, _ in counts], dtype=np.float32)
        self.targets = [v for v, _ in counts]
        self.text = [syntax(v) for v, _ in counts]
        self.y = np.array([y for _, y in counts])
        self.w = np.array(list(counts.values()))
        normal = {v for v, y in counts if y == 0}
        self.stats = {
            "rows": int(self.w.sum()),
            "rejected": rejected,
            "development_overlap": seen,
            "groups": len(set(self.keys)),
            "positives": int(self.w @ self.y),
            "positive_identical_to_negative": sum(
                n for (v, y), n in counts.items() if y and v in normal
            ),
            "calibration_benign": int(self.w[self.cal & (self.y == 0)].sum()),
        }
        print(name, self.stats, flush=True)


def train(domains):
    x = []
    texts = []
    y = []
    weights = []
    for d in domains:
        m = ~d.cal
        x.append(d.x[m])
        texts.extend(t for t, keep in zip(d.text, m, strict=True) if keep)
        y.append(d.y[m])
        w = d.w[m]
        weights.append(w / np.bincount(y[-1], weights=w)[y[-1]])
    w = np.concatenate(weights)
    return np.vstack(x), texts, np.concatenate(y), w / w.mean()


def fit(dev):
    trees = []
    for subset in [dev[:1], dev]:
        x, t, y, w = train(subset)
        tree = lgb.LGBMClassifier(
            n_estimators=130,
            num_leaves=24,
            learning_rate=0.06,
            min_child_samples=35,
            reg_lambda=2,
            random_state=71,
            n_jobs=4,
            verbosity=-1,
            deterministic=True,
            force_col_wise=True,
        )
        tree.fit(x, y, sample_weight=w)
        trees.append(tree.booster_)
    lr = LogisticRegression(C=4, max_iter=500, tol=1e-6).fit(HASH.transform(t), y, sample_weight=w)
    return *trees, lr


def scores(models, d):
    a, b, lr = models
    p = b.predict(d.x, num_threads=4)
    s = lr.predict_proba(HASH.transform(d.text))[:, 1]
    return dict(zip(NAMES, (a.predict(d.x, num_threads=4), p, s, np.minimum(p, s)), strict=True))


def threshold(d, p):
    m = d.cal & (d.y == 0)
    if not m.any():
        raise ValueError("Missing negative calibration data")
    return max(0.5, float(np.quantile(np.repeat(p[m], d.w[m]), 0.99, method="higher")))


def metrics(d, p, cut, m):
    y = d.y[m]
    w = d.w[m]
    s = p[m]
    tn, fp, fn, tp = map(int, np.bincount(2 * y + (s >= cut), weights=w, minlength=4))
    return {
        "threshold": cut,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": tp / max(1, tp + fp),
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fn + fp),
        "fp_per_100k": 100000 * fp / (fp + tn),
        "ap": float(average_precision_score(y, s, sample_weight=w)),
    }


def paired(d, s, cuts, n=500):
    index = defaultdict(lambda: len(index))
    ids = np.array([index[k] for k in d.keys])
    counts = []
    for name, p in s.items():
        pred = p >= cuts[name]
        counts.extend(np.bincount(ids, weights=d.w * z) for z in [2 * pred * d.y, pred + d.y])
    data = np.array(counts).T
    rng = np.random.default_rng(42)
    deltas = []
    for _ in range(n):
        total = data[rng.integers(0, len(data), len(data))].sum(axis=0)
        f1 = total[::2] / np.maximum(total[1::2], 1)
        deltas.append(f1 - f1[0])
    return {
        name: np.quantile(np.array(deltas)[:, i], [0.025, 0.975]).tolist()
        for i, name in enumerate(s)
        if i
    }


def study(old):
    paths = files(old)
    manifest = {p.name: digest(p) for batch in paths.values() for p in batch}
    dev = [Domain(name, examples(name, paths[name]), set()) for name in DEV]
    seen = set().union(*(set(d.keys) for d in dev))
    models = fit(dev)
    cal = [scores(models, d) for d in dev]
    cuts = {
        k: max(
            threshold(d, s[k])
            for d, s in zip(dev, cal, strict=True)
            if k != "single" or d.name == DEV[0]
        )
        for k in NAMES
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, tree in zip(NAMES[:2], models[:2], strict=True):
        tree.save_model(str(OUTPUT / (name + ".txt")))
    np.savez(OUTPUT / "syntax.npz", coef=models[2].coef_, intercept=models[2].intercept_)
    (OUTPUT / "thresholds.json").write_text(json.dumps(cuts))
    result = {
        "sha256": manifest,
        "development": {d.name: d.stats for d in dev},
        "thresholds": cuts,
        "external": {},
    }
    for name in EXTERNAL:
        d = Domain(name, examples(name, paths[name]), seen)
        s = scores(models, d)
        frozen = {k: metrics(d, p, cuts[k], np.ones(len(p), bool)) for k, p in s.items()}
        adaptation = {
            k: {
                "before": metrics(d, p, cuts[k], ~d.cal),
                "after": metrics(d, p, threshold(d, p), ~d.cal),
            }
            for k, p in s.items()
        }
        result["external"][name] = {
            "sample": d.stats,
            "frozen": frozen,
            "adaptation": adaptation,
            "paired_f1_delta_vs_single_95": paired(d, s, cuts),
        }
    result["eligible"] = [
        k
        for k in NAMES
        if all(
            e["frozen"][k]["recall"] >= 0.8 and e["frozen"][k]["fp_per_100k"] <= 1000
            for e in result["external"].values()
        )
    ]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sih", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/transfer-results.json")
    args = parser.parse_args()
    args.out.write_text(json.dumps(study(args.sih), indent=2) + "\n", encoding="utf8")
