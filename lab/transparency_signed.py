"""Repeatable, matched evidence-delivery experiments. Private keys live in memory only."""

import argparse
import json
import sqlite3
from collections import Counter
from itertools import combinations
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import transparency as log
from hellix.collector import attest
from hellix.ingest import parse, unique
from hellix.lineage import evaluate_rows
from hellix.trust import ROOT, Registry, registry
from lab.business_signed import validated_rows
from lab.contact_signed import b64, signed
from lab.lineage_signed import payment
from lab.lineage_signed import setup as lineage_setup

OP = "archive"
PEERS = ("monitor-A", "monitor-B", "monitor-C", "monitor-D")
STAGES = ("intact", "delivery", "registration", "replacement")


def setup(site):
    keys, pins = lineage_setup(site)
    for name in (OP, *PEERS):
        key = Ed25519PrivateKey.generate()
        keys[name] = key
        pins[name] = {
            "domain": name,
            "source": log.OPERATOR if name == OP else log.WITNESS,
            "service": site,
            "public_key": b64(key.public_key().public_bytes_raw()),
        }
    return keys, pins


def login(site, keys, index=0):
    return signed(site, keys, Ed25519PrivateKey.generate(), index, "direct", prefix="Z")


def checkpoint(event, keys, trust, db, previous=None):
    candidate = log.propose(event, trust, event.at, keys[OP].sign, previous)
    signatures = tuple(log.witness(candidate, trust, k, keys[k].sign, db) for k in PEERS)
    return candidate.model_copy(update={"witnesses": signatures})


def remove(batch, keys, indices):
    event = batch[2]
    claims = tuple(
        c for i, c in enumerate(event.intent.business.evidence.lineage) if i not in indices
    )
    edited = log.with_reports(event, claims).model_copy(update={"issuer": None, "signature": None})
    return [*batch[:2], attest(edited, event.issuer, keys[event.issuer].sign), batch[3]]


def scenario(start, keys, pins, kind, coalition, stage, drop=None, prefix="Z"):
    def make(members):
        return payment(
            start,
            keys,
            pins,
            prefix=prefix,
            conflict=kind == "omission",
            hide=members if kind == "omission" else (),
            invent=members if kind == "fabrication" else (),
        )

    original = make(coalition)
    sent = original
    if stage in ("registration", "delivery"):
        sent = remove(original, keys, drop if drop is not None else set(range(5)) - set(coalition))
        if stage == "registration":
            original = sent
    if stage == "replacement":
        sent = make(range(5))
    if log.scope(original[2]) != log.scope(sent[2]):
        raise ValueError("Unmatched payments")
    return original, sent


def run(original, sent, keys, trust):
    db = sqlite3.connect(":memory:")
    try:
        cp = checkpoint(original[2], keys, trust, db)
    finally:
        db.close()
    e, row, _ = next(evaluate_rows(sent, trust))
    anchor = log.head(cp.entry)
    receipt = log.check([cp], e.service, trust, anchor)[e.id]
    check = log.assess(e, row, sent[0], trust, receipt)
    baseline = row["lineage"]["decision"]
    return {
        "prior": baseline,
        "presence": baseline if len(e.intent.business.evidence.lineage) == 5 else "undecided",
        "full": check["decision"],
        "loss": check["loss"],
    }


def study():
    site = "ledger.trial"
    keys, pins = setup(site)
    trust = Registry(pins)
    start = login(site, keys)
    summary = []
    for kind in ("omission", "fabrication"):
        for size in range(6):
            for stage in STAGES:
                trials = [
                    run(*scenario(start, keys, pins, kind, subset, stage), keys, trust)
                    for subset in combinations(range(5), size)
                ]
                summary.append(
                    {
                        "kind": kind,
                        "size": size,
                        "stage": stage,
                        "n": len(trials),
                        **{k: dict(Counter(r[k] for r in trials)) for k in trials[0]},
                    }
                )
    paired = []
    for subset in combinations(range(5), 2):
        result = run(
            *scenario(start, keys, pins, "omission", (0, 1, 2), "delivery", subset), keys, trust
        )
        paired.append({"removed": subset, **result})
    return {"conditions": summary, "paired": paired}


def demo():
    site = "delta.demo"
    keys, pins = setup(site)
    trust = Registry(pins)
    events = []
    chain = []
    db = sqlite3.connect(":memory:")
    try:
        for i, (kind, size, stage) in enumerate(
            [
                ("omission", 3, "delivery"),
                ("omission", 3, "registration"),
                ("omission", 3, "intact"),
                ("omission", 3, "replacement"),
                ("fabrication", 3, "intact"),
                ("omission", 0, "intact"),
                ("fabrication", 0, "intact"),
                ("omission", 5, "intact"),
                ("fabrication", 0, "delivery"),
            ]
        ):
            original, sent = scenario(
                login(site, keys, i),
                keys,
                pins,
                kind,
                tuple(range(size)),
                stage,
                drop=(1,) if i == 8 else None,
            )
            chain.append(
                checkpoint(original[2], keys, trust, db, chain[-1].entry if chain else None)
            )
            events.extend(sent)
    finally:
        db.close()
    pins[OP]["log_head"] = log.head(chain[-1].entry)
    log.check(chain, site, Registry(pins), pins[OP]["log_head"])
    for name, records in (("transparency", events), ("transparency-log", chain)):
        with (ROOT / f"bench/{name}.jsonl").open("x", encoding="utf8") as f:
            for item in records:
                f.write(item.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/transparency-collectors.json").open("x", encoding="utf8") as f:
        json.dump(pins, f, indent=2)


def field(records, labels, trust):
    rows = validated_rows(records, trust, labels, evaluate_rows)
    service = records[0].service
    status, index = log.audit(records, trust, service, log.location(service))
    lookup = {e.id: e for e in records}
    result = Counter()
    losses = Counter()
    for e, row, _ in rows:
        check = log.assess(
            e,
            row,
            lookup.get(row.get("login")),
            trust,
            index.get(e.id),
            status.get("complete_window", False),
        )
        result[("marked " if labels[e.id] else "ordinary ") + check["decision"]] += 1
        losses[check["loss"]] += 1
    return {"window": status, "decisions": result, "loss": losses}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--field", nargs=2, type=Path, metavar=("RECORDS", "LABELS"))
    args = parser.parse_args()
    if args.field:
        a, b = args.field
        print(
            json.dumps(
                field(
                    parse(a.read_text(encoding="utf8")),
                    json.loads(b.read_text(encoding="utf8"), object_pairs_hook=unique),
                    registry(),
                ),
                indent=2,
            )
        )
    else:
        report = study()
        (ROOT / "docs/transparency-signed.json").write_text(json.dumps(report, indent=2) + "\n")
        print(sum(r["n"] for r in report["conditions"]), "matched trials")
