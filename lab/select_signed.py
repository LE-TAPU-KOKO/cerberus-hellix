"""Signed, isolated scenario stress tests and optional field replay with adjudications."""

import argparse
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np

from hellix.collector import attest, sign_context
from hellix.ingest import parse, unique
from hellix.schema import CheckAssertion
from hellix.selective import allocate
from hellix.trust import registry
from hellix.uncertainty import plan, resolve
from lab.context_data import ROOT
from lab.context_eval import metrics
from lab.signed_replay import replay
from lab.signed_stress import simulate


def evaluate(records, trust, truth):
    if len({e.service for e in records}) != 1 or any(
        e.kind not in ("allow", "deny") or e.operation != "login" for e in records
    ):
        raise ValueError("Expected one login stream")
    events = {e.id: e for e in records}
    if (
        not isinstance(truth, dict)
        or len(events) != len(records)
        or set(events) != set(truth)
        or any(type(v) != int or v not in (0, 1) for v in truth.values())
    ):
        raise ValueError("Every login needs one independent binary label")
    rows = [(key, plan(r)) for key, r, _ in replay(records, trust) if r["first"]]
    if not rows:
        raise ValueError("No first observations")
    n = len(rows)
    y = np.array([truth[k] for k, _ in rows])
    valid = np.array([p["status"] == "ready" for _, p in rows])
    prior = np.array([p.get("prior", 0.0) for _, p in rows])
    gain = np.array([p.get("gain", 0.0) for _, p in rows])
    eligible = np.flatnonzero(valid)
    out = {}
    for key, method, budget in [
        ("none", "value", 0),
        ("random", "random", 0.2),
        ("entropy", "entropy", 0.2),
        ("risk", "risk", 0.2),
        ("value", "value", 0.2),
        ("full", "value", 1),
    ]:
        asked = np.zeros(n, dtype=bool)
        if eligible.size:
            asked[eligible] = allocate(
                prior[valid], gain[valid], np.zeros(eligible.size), budget, method
            )
        if method == "value":
            asked &= gain > 0.01
        final = [resolve(p, events[k], trust, asked[i]) for i, (k, p) in enumerate(rows)]
        replies = Counter(r["reply"] for r, yes in zip(final, asked, strict=True) if yes)
        scores = np.array([r.get("after", np.nan) for r in final])
        flags = np.array([r["final"] == "review" for r in final])
        decisions = np.array([r["final"] != "undecided" for r in final])
        out[key] = {
            **metrics(y, scores, flags),
            "asked": int(asked.sum()),
            "answered": replies["conflict"] + replies["consistent"],
            "replies": dict(replies),
            "undecided": int((~decisions).sum()),
            "undecided_marks": int(y[~decisions].sum()),
            "error_when_decided": float((flags[decisions] != y[decisions]).mean())
            if decisions.any()
            else None,
            "brier": float(np.mean((scores[valid] - y[valid]) ** 2)) if valid.any() else None,
        }
    return out


def stress():
    records, trust, keys, truth = simulate(
        "hybrid", 2000, 910, rates=(0.06, 0.18, 0.17), pool=0.22, native=True
    )
    original = {k: plan(r) for k, r, _ in replay(records, trust)}
    # Matched records and hidden outcomes. Only the verifier changes across these runs.
    random = np.random.default_rng(412).random((len(records), 2))
    result = {}
    for kind in ("expected", "degraded", "missing"):
        samples = []
        for i, e in enumerate(records):
            proposal = original[e.id]
            if proposal["status"] != "ready" or kind == "missing":
                samples.append(e)
                continue
            method = proposal["method"]
            if kind == "degraded":
                hit, fp, avail = 0.45, 0.15, 0.70
            elif method == "possession":
                hit, fp, avail = 0.94, 0.008, 0.91 if e.directory.factor == "strong" else 0.55
            else:
                hit, fp, avail = 0.76, 0.002, 0.98
            reply = "conflict" if random[i, 0] < (hit if truth[e.id] else fp) else "consistent"
            if random[i, 1] >= avail:
                reply = "unavailable"
            claim = CheckAssertion(
                method=method,
                result=reply,
                issuer="Verification",
                observed=e.at - timedelta(seconds=2),
                issued=e.at - timedelta(seconds=1),
                expires=e.at + timedelta(seconds=90),
            )
            login = e.model_copy(update={"signature": None, "issuer": None})
            check = sign_context(login, claim, keys["Verification"].sign)
            samples.append(
                attest(
                    login.model_copy(update={"check": check}),
                    "Authorization",
                    keys["Authorization"].sign,
                )
            )
        result[kind] = evaluate(samples, trust, truth)
        print(kind, result[kind]["value"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluate a single signed site, or reproduce the synthetic study."
    )
    parser.add_argument("--site", nargs=2, type=Path, metavar=("LOGINS", "LABELS"))
    args = parser.parse_args()
    if args.site:
        logins, labels = args.site
        report = evaluate(
            parse(logins.read_text(encoding="utf8")),
            registry(),
            json.loads(labels.read_text(encoding="utf8"), object_pairs_hook=unique),
        )
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        (ROOT / "docs/select-signed.json").write_text(
            json.dumps(stress(), indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
