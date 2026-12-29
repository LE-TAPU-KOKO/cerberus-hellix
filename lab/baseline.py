"""Offline attempt-label diagnostic. Never deploy this exploratory model as an outcome verifier."""

import argparse
import json
import platform
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import sklearn
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.utils import shuffle

from .audit import digest, rows

SEED = 42


def canonical(value):
    for _ in range(3):
        decoded = unquote(value)
        if decoded == value:
            break
        value = decoded
    return re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", unicodedata.normalize("NFKC", value).lower()
    ).strip()[:1000]


def load(path):
    data = [(canonical(r["full_url"]), int(r["label"])) for r in rows(path)]
    texts, labels = zip(*data, strict=True)
    if set(labels) != {0, 1}:
        raise ValueError("Expected both binary classes.")
    return np.array(texts, dtype=object), np.array(labels)


def splits(text, y, seed=SEED):
    ids = shuffle(np.arange(len(y)), random_state=seed)
    train, temp = train_test_split(ids, test_size=0.3, random_state=seed, stratify=y[ids])
    _, test = train_test_split(temp, test_size=0.5, random_state=seed, stratify=y[temp])
    yield "historical_rows", train, test
    train, temp = next(
        GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=seed).split(text, y, text)
    )
    _, test = next(
        GroupShuffleSplit(n_splits=1, test_size=0.5, random_state=seed).split(
            text[temp], y[temp], text[temp]
        )
    )
    test = temp[test]
    if set(text[train]) & set(text[test]):
        raise ValueError("Group overlap")
    yield "normalized_groups", train, test


def compare(path, transfer):
    text, y = load(path)
    other, z = load(transfer)
    params = {
        "analyzer": "char",
        "ngram_range": (3, 5),
        "n_features": 2**17,
        "alternate_sign": False,
    }
    vectorizer = HashingVectorizer(**params)
    config = {"loss": "log_loss", "random_state": SEED, "alpha": 1e-5, "max_iter": 15, "tol": None}
    # Hashing has no trainable vocabulary. Materialize each distinct string only once.
    unique, refs = np.unique(np.concatenate([text, other]), return_inverse=True)
    matrix = vectorizer.transform(unique)
    runs = []

    def test_case(name, model, train, test, labels):
        if set(labels) != {0, 1}:
            raise ValueError("Both classes required in every evaluation.")
        score = model.decision_function(matrix[refs[test]])
        pred = score >= 0
        tn, fp, fn, tp = confusion_matrix(labels, pred, labels=[0, 1]).ravel().tolist()
        precision, recall, f1, _ = precision_recall_fscore_support(
            labels, pred, average="binary", zero_division=0
        )
        runs.append(
            {
                "split": name,
                "split_seed": seed,
                "train": len(train),
                "test": len(test),
                "normalized_overlap": int(np.isin(refs[test], refs[train]).sum()),
                "tn": tn,
                "fp": fp,
                "fn": fn,
                "tp": tp,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "average_precision": average_precision_score(labels, score),
            }
        )

    for seed in range(SEED, SEED + 5):
        for name, train, test in splits(text, y, seed):
            model = SGDClassifier(**config).fit(matrix[refs[train]], y[train])
            test_case(name, model, train, test, y[test])
            if name == "historical_rows":
                external = np.arange(len(text), len(text) + len(other))
                keep = ~np.isin(refs[external], refs[train])
                test_case("second_csv_unseen", model, train, external[keep], z[keep])
    return {
        "python": platform.python_version(),
        "sklearn": sklearn.__version__,
        "numpy": np.__version__,
        "inputs": [digest(path), digest(transfer)],
        "features": params,
        "estimator": config,
        "runs": runs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training", type=Path)
    parser.add_argument("transfer", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.training, args.transfer), indent=2))
