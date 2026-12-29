"""Generate audited, signed laboratory streams or compile a local adjudication file."""

import argparse
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path
from random import Random

import numpy as np
from pydantic import AwareDatetime, TypeAdapter

from hellix.collector import attest, sign_context
from hellix.context import annotate
from hellix.ingest import parse, unique
from hellix.reliability import Audit, Observation, gate, scope, token
from hellix.schema import CheckAssertion
from hellix.trust import registry
from hellix.uncertainty import plan, resolve
from lab.context_data import ROOT
from lab.context_eval import metrics
from lab.signed_stress import simulate


def proposals(records, trust):
    if (
        not records
        or len({e.id for e in records}) != len(records)
        or any(
            e.operation != "login"
            or e.kind not in ("allow", "deny")
            or not e.principal
            or not e.origin
            or trust.verify(e) != "verified"
            for e in records
        )
    ):
        raise ValueError("One authenticated login per event ID required")
    cases = [
        {"id": t, "graph": {"inductive": {}}} for t in sorted({e.transaction for e in records})
    ]
    annotate(records, cases, trust)
    return {key: plan(row) for c in cases for key, row in c["graph"]["context"].items()}


def compile_audit(records, truth, trust):
    if not isinstance(truth, dict) or set(truth) != {e.id for e in records}:
        raise ValueError("Independent complete adjudication required")
    plans = proposals(records, trust)
    stamp = TypeAdapter(AwareDatetime)
    rows = []
    fixed = []
    for e in records:
        label = truth[e.id]
        if (
            not isinstance(label, dict)
            or set(label) != {"mark", "available"}
            or type(label["mark"]) != int
            or label["mark"] not in (0, 1)
        ):
            raise ValueError("Invalid adjudication")
        if stamp.validate_python(label["available"]) <= e.at:
            raise ValueError("Adjudication must follow login")
        p = plans[e.id]
        result = resolve(p, e, trust, p.get("recommend", False))
        fixed.append(result)
        if not p.get("recommend"):
            continue
        if "issuer" not in result:
            raise ValueError(
                "Every recommended request needs a valid signed reply, including outages"
            )
        rows.append(
            Observation(
                scope=scope(e, trust), token=token(e), at=e.at, reply=result["reply"], **label
            )
        )
    Audit(rows)
    return rows, fixed


def attach(e, result, method, keys):
    claim = CheckAssertion(
        method=method,
        result=result,
        issuer="Verification",
        observed=e.at - timedelta(seconds=2),
        issued=e.at - timedelta(seconds=1),
        expires=e.at + timedelta(seconds=90),
    )
    login = e.model_copy(update={"signature": None, "issuer": None})
    check = sign_context(login, claim, keys["Verification"].sign)
    return attest(
        login.model_copy(update={"check": check}), "Authorization", keys["Authorization"].sign
    )


def summary(y, values):
    scores = np.array([v.get("after", np.nan) for v in values])
    ok = np.isfinite(scores)
    flagged = np.array([v["final"] == "review" for v in values])
    abstain = np.array([v["final"] == "undecided" for v in values])
    return {
        **metrics(y, scores, flagged),
        "brier": float(((scores[ok] - y[ok]) ** 2).mean()) if ok.any() else None,
        "undecided": int(abstain.sum()),
        "missed_low": int(y[~abstain & ~flagged].sum()),
        "applied": sum(v.get("used", v.get("reply") in ("consistent", "conflict")) for v in values),
        "states": dict(Counter(v.get("reply", v["status"]) for v in values)),
    }


def stress(scenario, seed=804, n=4800):
    events, trust, keys, truth = simulate(
        scenario, n, seed, rates=(0.08, 0.21, 0.18), pool=0.27, native=True
    )
    plans = proposals(events, trust)
    rng = Random(seed + 1)
    records = []
    labels = {}
    for i, e in enumerate(events):
        labels[e.id] = {"mark": truth[e.id], "available": e.at + timedelta(seconds=50 * 30 - 1)}
        p = plans[e.id]
        if p.get("recommend"):
            hit, fp = (0.96, 0.01)
            if scenario == "reversal" and i >= n // 2:
                hit, fp = 0.06, 0.83
            response = "conflict" if rng.random() < (hit if truth[e.id] else fp) else "consistent"
            if rng.random() > 0.94 or scenario == "outage":
                response = "unavailable"
            e = attach(e, response, p["method"], keys)
        records.append(e)
    rows, fixed = compile_audit(records, labels, trust)
    audit = Audit(rows)
    guarded = [
        gate(f, e, trust, audit) if f["status"] == "ready" else f
        for f, e in zip(fixed, records, strict=True)
    ]
    prior = [
        dict(f, after=f["prior"], final=f["initial"], used=False, reply="no check")
        if f["status"] == "ready"
        else f
        for f in fixed
    ]
    y = np.array([truth[e.id] for e in records])
    out = {}
    for name, s in (
        ("before", slice(None, n // 2)),
        ("after", slice(n // 2, None)),
        ("lag", slice(n // 2, n // 2 + 50)),
    ):
        out[name] = {
            "requests": sum("issuer" in f for f in fixed[s]),
            **{
                method: summary(y[s], data[s])
                for method, data in (("prior", prior), ("fixed", fixed), ("guarded", guarded))
            },
        }
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compile", nargs=3, metavar=("EVENTS", "TRUTH", "OUTPUT"), type=Path)
    args = parser.parse_args()
    if args.compile:
        events, truth, dest = args.compile
        rows, _ = compile_audit(
            parse(events.read_text(encoding="utf8")),
            json.loads(truth.read_text(encoding="utf8"), object_pairs_hook=unique),
            registry(),
        )
        if not rows:
            raise ValueError("No eligible audit observations")
        with dest.open("x", encoding="utf8") as f:
            json.dump([r.model_dump(mode="json") for r in rows], f)
        print(len(rows), "audited requests")
    else:
        results = {}
        for scenario in ("stable", "reversal", "outage"):
            results[scenario] = stress(scenario)
            print(scenario, results[scenario]["after"]["guarded"], flush=True)
        (ROOT / "docs/domain-verification.json").write_text(
            json.dumps(results, indent=2, allow_nan=False) + "\n"
        )
