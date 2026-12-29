"""Replay a fixed permutation of the full signed grid with delayed exogenous audits."""

import json
import sqlite3
from contextlib import closing
from datetime import timedelta
from itertools import combinations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import adjudication as audit
from hellix import recovery as rec
from hellix import transparency as log
from hellix.adaptive import COSTS, History
from hellix.ingest import parse
from hellix.lineage import evaluate_rows
from hellix.trust import ROOT, Registry
from lab.adaptive_public import POLICIES, order, score
from lab.recovery_signed import OP, STAGES, b64, checkpoint, login, scenario, setup, snapshot


def demo():
    site = "harbor.demo"
    path = ROOT / "bench/recovery"
    pins = Registry(json.loads((ROOT / "bench/recovery-collectors.json").read_text()))
    at = min(x.at for x in parse((ROOT / "bench/recovery.jsonl").read_text()))
    records = []
    for j in range(48):
        truth = bool(j % 2)
        t = at - timedelta(hours=50 - j)
        records.append(
            audit.Audit(
                authorization=f"H-{j}",
                scope=log.digest(["sim", j]),
                observed=t,
                resolved=t + timedelta(seconds=20),
                conflict=truth,
                reports=(truth if j not in (0, 1, 14, 15) else not truth, truth, truth),
            )
        )
    keys = [Ed25519PrivateKey.generate() for _ in range(2)]
    book = audit.sign(
        audit.Ledger(
            service=site,
            roster=log.roster(pins, site),
            issued=at - timedelta(hours=1),
            records=tuple(records),
        ),
        [key.sign for key in keys],
    )
    anchor = audit.Anchor(
        service=site,
        head=audit.commitment(book),
        reviewers=tuple(
            audit.Reviewer(
                domain=f"oversight-{i}", public_key=b64(k.public_key().public_bytes_raw())
            )
            for i, k in enumerate(keys)
        ),
    )
    for filename, obj in (("reviewers.json", anchor), ("audits.json", book)):
        with (path / filename).open("x", encoding="utf8") as f:
            f.write(obj.model_dump_json(indent=2) + "\n")


FAULTS = ("accurate", "one", "two", "switch", "conceal", "all", "bad_audit")


def reports(kind, i, y):
    n = {
        "accurate": 0,
        "one": 1,
        "two": 2,
        "switch": 2 if i >= 128 else 0,
        "conceal": 2 if y else 0,
        "all": 3,
        "bad_audit": 3,
    }[kind]
    return tuple((not y) if j < n else y for j in range(3))


def study():
    site = "adaptive.trial"
    keys, pins = setup(site)
    trust = Registry(pins)
    grid = sorted(
        (
            (kind, subset, stage)
            for kind in ("omission", "fabrication")
            for size in range(6)
            for subset in combinations(range(5), size)
            for stage in STAGES
        ),
        key=order,
    )
    results = {k: {"all": {}, "second": {}} for k in FAULTS}
    histories = {(k, p): History() for k in FAULTS for p in POLICIES}
    for i, (kind, subset, stage) in enumerate(grid):
        truth = kind == "omission"
        start = login(site, keys, i)
        original, sent = scenario(start, keys, pins, kind, subset, stage, prefix="Y")
        with closing(sqlite3.connect(":memory:")) as db:
            cp = checkpoint(original[2], keys, trust, db)
        e, row, receipt = next(evaluate_rows(sent, trust))
        row["receipt"] = receipt
        pins[OP]["log_head"] = log.head(cp.entry)
        index = log.check([cp], site, trust, pins[OP]["log_head"])
        prior = log.assess(e, row, start, trust, index[e.id])
        row["transparency"] = {**prior, "log": {"state": "verified", "complete_window": True}}
        cache = {}
        for fault in FAULTS:
            answers = reports(fault, i, truth)
            if answers not in cache:
                current, books, proofs = snapshot(keys, pins, [(e, answers, {})])
                (item,) = rec.discover(site, books, {e.id: e}, index)
                cache[answers] = (item, books, proofs.__getitem__, current, e, row, start, cp)
            args = cache[answers]
            for policy in ("majority", "unanimous", "defer", *POLICIES):
                profile = "balanced"
                if policy == "defer":
                    decision, reads, cost = "undecided", 0, 0.0
                elif policy in ("majority", "unanimous"):
                    check = rec.verify(*args, unanimous=policy == "unanimous")
                    decision, reads = check["decision"], check["reads"]
                    cost = sum(COSTS[profile].reads[:reads])
                else:
                    period, profile = POLICIES[policy]
                    history = histories[fault, policy]
                    if period and i >= 4 and (i - 4) % period == 0:
                        past = grid[i - 4][0] == "omission"
                        history.update(
                            rec.ROLES,
                            reports(fault, i - 4, past),
                            not past if fault == "bad_audit" else past,
                        )
                    check = rec.verify(
                        *args, strategy="joint" if policy == "joint" else profile, history=history
                    )
                    decision, reads = check["decision"], check["reads"]
                    cost = check["assessment"]["read_cost"]
                for key in ("all", "second") if i >= 128 else ("all",):
                    score(
                        results[fault][key],
                        policy,
                        truth,
                        decision,
                        reads,
                        cost,
                        profile,
                        sum(s["suspended"] for s in check["sources"].values())
                        if policy in POLICIES
                        else 0,
                    )
    return results


if __name__ == "__main__":
    result = study()
    (ROOT / "docs/adaptive-signed.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
    for fault, groups in result.items():
        print(fault, groups["all"]["sparse"])
