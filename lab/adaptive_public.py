"""Held-out weak-signal and human panel replays. Never visit any listed site."""

import csv
import json
import re
from collections import defaultdict
from hashlib import sha256
from io import TextIOWrapper
from zipfile import ZipFile

from hellix.adaptive import COSTS, History, patterns, run
from lab.adaptive_data import ROOT, verified


def order(key):
    return sha256(str(key).encode()).digest()


def web(holdout=False):
    archive, entry, width, idx = (
        ("holdout.zip", "PhishingData.arff", 9, (2, 4, 0))
        if holdout
        else ("web.zip", "Training Dataset.arff", 30, (7, 13, 5))
    )
    grouped = defaultdict(set)
    with ZipFile(verified(archive)) as z, z.open(entry) as f:
        for line in f:
            if line[:1] not in (b"1", b"0", b"-"):
                continue
            *x, y = map(int, line.split(b","))
            if holdout and y == 0:
                continue
            if len(x) != width or y not in (-1, 1):
                raise ValueError("Unexpected website schema")
            grouped[tuple(x)].add(y)
    cases = [
        ((0, 1, 2), tuple(x[i] <= 0 for i in idx), next(iter(grouped[x])) == -1)
        for x in sorted(grouped, key=order)
        if len(grouped[x]) == 1
    ]
    return cases, {"unique": len(grouped), "contradictory": len(grouped) - len(cases)}


def phi():
    domains = {}
    with ZipFile(verified("phi.zip")) as z, z.open("PhiUSIIL_Phishing_URL_Dataset.csv") as f:
        for r in csv.DictReader(TextIOWrapper(f, encoding="utf-8-sig", newline="")):
            key = r["Domain"].strip().lower().rstrip(".")
            if not key or key in domains:
                continue
            values = [r[n] for n in ("IsHTTPS", "HasSocialNet", "HasCopyrightInfo", "label")]
            if not set(values) <= {"0", "1"}:
                raise ValueError("Unexpected website schema")
            domains[key] = ((0, 1, 2), tuple(v == "0" for v in values[:3]), values[-1] == "0")
    return [domains[k] for k in sorted(domains, key=order)[:10000]], {"unique": len(domains)}


def crowd(birds):
    votes = defaultdict(lambda: defaultdict(set))
    if birds:

        def pairs(data):
            return [(k, v == "true") for k, v in re.findall(r"(\d+):\s*(true|false)", data)]

        truth = dict(pairs(verified("truth.yaml").read_text()))
        for worker, block in re.findall(
            r"(\d+):\s*\{([^}]+)\}", verified("birds.yaml").read_text()
        ):
            for key, v in pairs(block):
                votes[key][worker].add(v)
    else:

        def rows(name):
            with verified(name).open(encoding="utf8") as f:
                for line in f:
                    *ids, value = line.strip().split("\t")
                    if value.lower() in ("yes", "no"):
                        yield *ids, value.lower() == "yes"

        truth = dict(rows("gold.txt"))
        for worker, key, v in rows("workers.txt"):
            if key in truth:
                votes[key][worker].add(v)
    cases = []
    for k in sorted(truth, key=order):
        ids = tuple(sorted((i for i, v in votes[k].items() if len(v) == 1), key=order)[:3])
        if len(ids) == 3:
            cases.append((ids, tuple(next(iter(votes[k][i])) for i in ids), truth[k]))
    if not cases:
        raise ValueError("No matched reference cases")
    return cases, {"reference": len(truth), "workers": len({i for ids, _, _ in cases for i in ids})}


def score(rows, policy, truth, decision, reads, spend, profile="balanced", quarantined=0):
    costs = COSTS[profile]
    counts = rows.setdefault(
        policy,
        {
            "correct": 0,
            "wrong_support": 0,
            "false_review": 0,
            "undecided": 0,
            "reads": 0,
            "suspended_slots": 0,
            "loss": 0.0,
        },
    )
    if decision == "undecided":
        loss = costs.delay
        counts["undecided"] += 1
    elif (decision == "review") == truth:
        loss = 0.0
        counts["correct"] += 1
    else:
        loss = costs.miss if truth else costs.alarm
        counts["wrong_support" if truth else "false_review"] += 1
    counts["reads"] += reads
    counts["loss"] = round(counts["loss"] + spend + loss, 6)
    counts["suspended_slots"] += quarantined


POLICIES = {
    "joint": (4, "balanced"),
    "cold": (0, "balanced"),
    "sparse": (4, "balanced"),
    "dense": (1, "balanced"),
    "expensive": (4, "expensive"),
    "urgent": (4, "urgent"),
}


def replay(cases, shift):
    rows = {}
    histories = {k: History() for k in POLICIES}
    sequence = []
    for pos, (ids, votes, truth) in enumerate(cases):
        if shift and pos >= len(cases) // 2:
            votes = (not votes[0], not votes[1], votes[2])
        for policy, (period, profile) in POLICIES.items():
            history = histories[policy]
            if period and pos >= 4 and (pos - 4) % period == 0:
                history.update(*sequence[pos - 4])
            sources = tuple(history.source(i) for i in ids)
            result = run(
                sources,
                votes.__getitem__,
                profile,
                groups=patterns(history, ids) if policy == "joint" else None,
            )
            score(
                rows,
                policy,
                truth,
                result["decision"],
                len(result["path"]),
                result["read_cost"],
                profile,
                sum(s.suspended for s in sources),
            )
        sequence.append((ids, votes, truth))
        for policy in ("majority", "unanimous", "defer"):
            reads = 0
            decision = "undecided"
            if policy == "majority":
                reads = 2 if votes[0] and votes[1] else 3
                decision = (
                    "review" if sum(votes) >= 2 else "undecided" if any(votes) else "supported"
                )
            if policy == "unanimous":
                reads = 2 if votes[0] != votes[1] else 3
                decision = "review" if all(votes) else "undecided" if any(votes) else "supported"
            score(rows, policy, truth, decision, reads, sum(COSTS["balanced"].reads[:reads]))
    return rows


def study():
    report = {}
    for name, get in (
        ("holdout", lambda: web(True)),
        ("web", web),
        ("phi", phi),
        ("spam", lambda: crowd(False)),
        ("birds", lambda: crowd(True)),
    ):
        cases, info = get()
        n = len(cases)
        report[name] = {
            **info,
            "n": n,
            "positive": sum(x[2] for x in cases),
            "sparse_audits": len(range(0, n - 4, 4)),
            "dense_audits": max(0, n - 4),
            "natural": replay(cases, False),
            "switch": replay(cases, True),
        }
        print(name, n, flush=True)
    return report


if __name__ == "__main__":
    (ROOT / "docs/adaptive-public.json").write_text(
        json.dumps(study(), indent=2) + "\n", encoding="utf8"
    )
