"""Reconstruct the archived split and merge using local files. No models loaded."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def overlap(path):
    from sklearn.model_selection import train_test_split
    from sklearn.utils import shuffle

    samples = shuffle([(r["full_url"], r["label"]) for r in rows(path)], random_state=42)

    def split(data, portion):
        return train_test_split(
            data, test_size=portion, random_state=42, stratify=[y for _, y in data]
        )

    train, temp = split(samples, 0.3)
    _, test = split(temp, 0.5)
    known = defaultdict(set)
    for url, label in train:
        known[url].add(label)
    single = [(u, y) for u, y in test if len(known.get(u, ())) == 1]
    return {
        "sha256": digest(path),
        "rows": len(samples),
        "unique_urls": len({u for u, _ in samples}),
        "test": len(test),
        "seen": sum(u in known for u, _ in test),
        "single_label": len(single),
        "agreement": sum(y in known[u] for u, y in single),
    }


def retention(path):
    groups = defaultdict(set)
    first = set()
    urls = set()
    n = 0
    for r in rows(path):
        if not r["src_port"] or not r["dst_port"]:
            continue
        key = (r["src_ip"], r["dst_ip"], int(r["src_port"]), int(r["dst_port"]))
        url = r["full_url"]
        n += 1
        if key not in groups:
            first.add(url)
        groups[key].add(url)
        urls.add(url)
    return {
        "sha256": digest(path),
        "requests": n,
        "groups": len(groups),
        "multiple": sum(len(s) > 1 for s in groups.values()),
        "distinct": len(urls),
        "retained": len(first),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("training", type=Path)
    p.add_argument("payloads", type=Path)
    args = p.parse_args()
    print(
        json.dumps({"split": overlap(args.training), "merge": retention(args.payloads)}, indent=2)
    )
