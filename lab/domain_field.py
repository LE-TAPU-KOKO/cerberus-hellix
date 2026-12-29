"""Evaluate a fresh native deployment. Never load present-site outcomes into a verifier."""

import argparse
import json
from pathlib import Path

import numpy as np

from hellix.domain import MODEL, encode
from hellix.ingest import parse, unique
from hellix.reliability import Audit, gate, load, token
from hellix.trust import registry
from hellix.uncertainty import resolve
from lab.domain_eval import checksum, evaluate
from lab.domain_extra import passed
from lab.domain_verify import proposals, summary


def field(events, trust, labels, audit):
    if len({e.service for e in events}) != 1:
        raise ValueError("Provide exactly one service")
    events = sorted(events, key=lambda e: e.at)
    plans = proposals(events, trust)
    rows = (
        (
            int(e.at.replace(microsecond=0).timestamp()) - 946684800,
            e.principal,
            e.origin_group,
            e.origin,
        )
        for e in events
    )
    x = np.asarray(list(encode(rows)), dtype=np.float32)
    cards = json.loads(MODEL.read_text())
    if any(token(e) in audit.tokens for e in events):
        raise ValueError("Audit and field evaluation must be disjoint")
    fixed = []
    guarded = []
    first = []
    for e, cold in zip(events, x[:, 0], strict=True):
        if not cold:
            continue
        first.append(e.id)
        p = plans[e.id]
        f = resolve(p, e, trust, p.get("recommend", False))
        fixed.append(f)
        guarded.append(gate(f, e, trust, audit) if f["status"] == "ready" else f)
    if (
        not isinstance(labels, dict)
        or set(labels) != set(plans)
        or any(type(v) != int or v not in (0, 1) for v in labels.values())
    ):
        raise ValueError("Include one binary adjudication per login")
    results = evaluate(cards, x, np.array([labels[e.id] for e in events]))
    y = np.array([labels[key] for key in first])
    return {
        "model_sha256": checksum(MODEL),
        "transfer": results,
        "screen": {k: passed(v) for k, v in results.items()},
        "checks_on_first": {
            "recommended": sum(f.get("recommend", False) for f in fixed),
            "fixed": summary(y, fixed),
            "guarded": summary(y, guarded),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("events", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            field(
                parse(args.events.read_text(encoding="utf8")),
                registry(),
                json.loads(args.labels.read_text(encoding="utf8"), object_pairs_hook=unique),
                load(args.audit) if args.audit else Audit(),
            ),
            allow_nan=False,
            indent=2,
        )
    )
