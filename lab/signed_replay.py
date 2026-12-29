"""Evaluate native signed logins. The model never sees outcome labels at scoring time."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from hellix import context, graph
from hellix.engine import analyze
from hellix.ingest import parse
from hellix.trust import registry
from lab.context_eval import metrics


def replay(records, trust):
    cases = analyze(records, trust=trust)["cases"]
    status = graph.build(cases)
    if status["inductive"]["state"] != "shadow":
        raise ValueError("Load the frozen graph before replay")
    context.annotate(records, cases, trust)
    views = {c["id"]: c["graph"] for c in cases}
    for e in sorted(records, key=lambda e: e.at):
        if e.kind not in ("allow", "deny") or e.operation != "login":
            continue
        if trust.verify(e) != "verified" or not e.principal or not e.origin:
            raise ValueError("Expected a verified login with a principal and origin")
        view = views[e.transaction]
        yield e.id, view["context"][e.id], view["inductive"].get(e.id, {})


def feature(row, g):
    if row["state"] != "verified":
        return None
    return [
        float(row["age_seconds"] <= 86400),
        float(row["age_seconds"] <= 60),
        float(row["privileged"]),
        float(row["factor"] == "weak"),
        float(row["binding"] == "mismatch"),
        float(row["managed"] is False),
        float(row["compliant"] is False),
        min(row["others"], 5),
        float(row["graph_flag"] is not None),
        g["frozen"] if row["graph_flag"] is not None else 0.0,
    ]


def predictions(batch, model=None):
    graph_scores = []
    graph_flags = []
    rule = []
    for _, row, g in batch:
        used = g.get("context") in ("known origin", "returning")
        graph_scores.append(g["frozen"] if used else np.nan)
        graph_flags.append(used and g["flag"])
        rule.append(row.get("points", np.nan))
    out = {
        "graph": (np.array(graph_scores), np.array(graph_flags, dtype=bool)),
        "hybrid": (np.array(rule), np.array(rule) >= 3),
    }
    if model:
        scores = np.full(len(batch), np.nan)
        for i, (_, row, g) in enumerate(batch):
            x = feature(row, g)
            if x is not None:
                scores[i] = np.dot(model["weights"], x) + model["bias"]
        out["learned"] = (scores, scores > model["cutoff"])
    return out


def evaluate(batch, truth, model=None):
    if not batch or len(truth) != len(batch) or {r[0] for r in batch} != set(truth):
        raise ValueError("Exactly one disposition required per login")
    if any(type(y) != int or y not in (0, 1) for y in truth.values()):
        raise ValueError("Dispositions must be 0 or 1")
    scores = predictions(batch, model)
    y = np.array([truth[k] for k, _, _ in batch])
    first = np.array([row["first"] for _, row, _ in batch])
    return {
        "verification": dict(Counter(row["state"] for _, row, _ in batch)),
        **{
            key: {name: metrics(y[mask], s[mask], f[mask]) for name, (s, f) in scores.items()}
            for key, mask in (("all", np.ones(len(y), bool)), ("first", first))
        },
    }


if __name__ == "__main__":
    from hellix.ingest import unique

    parser = argparse.ArgumentParser(
        description="Evaluate one signed, independently adjudicated site offline."
    )
    parser.add_argument("logins", type=Path)
    parser.add_argument("dispositions", type=Path)
    args = parser.parse_args()
    records = parse(args.logins.read_text(encoding="utf8"))
    if len({r.service for r in records}) != 1 or any(
        r.operation != "login" or r.kind not in ("allow", "deny") for r in records
    ):
        parser.error("Provide one service containing only login decisions.")
    batch = list(replay(records, registry()))
    truth = json.loads(args.dispositions.read_text(encoding="utf8"), object_pairs_hook=unique)
    model = json.loads(
        (Path(__file__).resolve().parents[1] / "docs/signed-stress.json").read_text()
    )["model"]
    summary = evaluate(batch, truth, model)
    pooled = json.loads(
        (Path(__file__).resolve().parents[1] / "docs/context-transfer.json").read_text()
    )["model"]
    second = evaluate(batch, truth, pooled)
    for cohort in ("all", "first"):
        summary[cohort]["pooled"] = second[cohort]["learned"]
    print(json.dumps(summary, indent=2, allow_nan=False))
