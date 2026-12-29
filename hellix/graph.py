"""Causal, service-scoped evidence graph. Hypotheses never supply policy predicates."""

from collections import OrderedDict, defaultdict
from datetime import datetime
from itertools import groupby

import numpy as np

from .behavior import Timeline, explain, load_bundle, predict
from .inductive import annotate

WINDOW = 86400
FACETS = ("principal", "origin", "resource")


def build(cases):
    by_tx = {c["id"]: c for c in cases}
    facts = []
    for case in cases:
        case["graph"] = {"facts": [], "links": [], "sequences": [], "patterns": [], "inductive": {}}
        for e in case["events"]:
            if case["verification"]["records"][e["id"]] != "verified":
                continue
            fields = {k: e[k] for k in FACETS if e.get(k)}
            if not fields:
                continue
            case["graph"]["facts"].append({"id": e["id"], "entities": fields})
            facts.append((int(datetime.fromisoformat(e["at"]).timestamp()), e))
    facts.sort(key=lambda pair: (pair[0], pair[1]["id"]))
    # Each key retains only the latest direct observation. Never union identities transitively.
    previous = {}
    ambiguous = 0
    timelines = defaultdict(Timeline)
    denied = defaultdict(OrderedDict)
    series = []
    for second, group in groupby(facts, key=lambda pair: pair[0]):
        rows = [e for _, e in group]
        batch = defaultdict(lambda: defaultdict(set))
        evidence = defaultdict(list)
        updates = {}
        new_denials = []
        for e in rows:
            service = e["service"]
            case = by_tx[e["transaction"]]
            links = case["graph"]["links"]
            for facet in FACETS:
                if not e.get(facet):
                    continue
                key = (service, facet, e[facet])
                if key in updates:
                    updates[key] = None
                else:
                    updates[key] = e
                if key not in previous or len(links) >= 12:
                    continue
                before, other = previous[key]
                if other is None:
                    if second - before <= WINDOW:
                        ambiguous += 1
                    continue
                if second - before > WINDOW or other["transaction"] == e["transaction"]:
                    continue
                relation = "same " + facet
                if (
                    facet != "principal"
                    and e.get("principal")
                    and other.get("principal")
                    and e["principal"] != other["principal"]
                ):
                    relation = "different principals on one " + facet
                links.append(
                    {
                        "via": facet,
                        "value": e[facet],
                        "relation": relation,
                        "current": e["id"],
                        "prior": other["id"],
                        "case": other["transaction"],
                        "seconds": second - before,
                    }
                )
            if (
                e["kind"] in ("allow", "deny")
                and e.get("operation") == "login"
                and e.get("origin")
                and e.get("principal")
            ):
                # Two-hop link from a later allowance through its signed origin to earlier denials.
                history = denied[service, e["origin"]]
                if e["kind"] == "deny":
                    new_denials.append(e)
                else:
                    citations = [
                        {
                            "case": tx,
                            "id": row["id"],
                            "seconds": second - prior,
                            "same_principal": row["principal"] == e["principal"],
                        }
                        for tx, (prior, row) in reversed(history.items())
                        if tx != e["transaction"] and second - prior <= 300
                    ][:5]
                    if len(citations) >= 3:
                        case["graph"]["patterns"].append(
                            {"id": e["id"], "prior_denials": citations}
                        )
                batch[service][e["principal"]].add(e["origin"])
                evidence[service, e["principal"]].append(e)
        for entry in new_denials:
            history = denied[entry["service"], entry["origin"]]
            tx = entry["transaction"]
            history[tx] = (second, entry)
            history.move_to_end(tx)
            if len(history) > 6:
                history.popitem(last=False)
        for key, e in updates.items():
            previous[key] = second, e
        for service, users in batch.items():
            for actor, context in timelines[service].advance(second, users):
                series.append((context, evidence[service, actor]))
    result = {
        "facts": len(facts),
        "ambiguous": ambiguous,
        "links": sum(len(c["graph"]["links"]) for c in cases),
        "steps": len(series),
        "state": "no signed login history",
    }
    try:
        result["inductive"] = annotate(series, by_tx)
    except Exception:  # noqa: BLE001 - never promote unavailable research scores to evidence
        result["inductive"] = {"state": "error"}
    if not series:
        return result
    scores = None
    try:
        bundle = load_bundle()
        if bundle is None:
            result["state"] = "unavailable"
        else:
            weights, card = bundle
            x = np.array([list(context) for context, _ in series], dtype=np.uint8)
            predictions = predict(x, weights)
            if not all(np.isfinite(v).all() for v in predictions.values()):
                raise ValueError("Non-finite behavior scores")
            scores = [
                {
                    name: {
                        "surprise": float(values[i]),
                        "tail": bool(values[i] > card["limits"][name]),
                    }
                    for name, values in predictions.items()
                }
                for i in range(len(series))
            ]
            result.update(state="shadow", version=card["version"])
    except Exception:  # noqa: BLE001 - advisory scoring must not interrupt verification
        result["state"] = "error"
    for i, (context, events) in enumerate(series):
        grouped = defaultdict(list)
        for e in events:
            grouped[e["transaction"]].append(e["id"])
        for tx, ids in grouped.items():
            by_tx[tx]["graph"]["sequences"].append(
                {
                    "ids": ids,
                    "simultaneous": len(events),
                    **explain(context[-1]),
                    "scores": scores[i] if scores is not None else {},
                }
            )
    return result
