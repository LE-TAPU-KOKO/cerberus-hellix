"""Evidence pointers for analysts. Model scores and recovered records never set impact."""

from collections import Counter

from ..engine import decide

LAYERS = ("intent", "business", "legitimacy", "coordination", "lineage", "transparency")


def controls(case):
    for row in case.get("intent", []):
        steps = []
        for key in LAYERS:
            data = row if key == "intent" else row.get(key)
            if data is not None:
                steps.append({"check": key, "decision": data["decision"], "reason": data["reason"]})
        receipt = row.get("receipt") or {}
        yield {
            "id": row["id"],
            "steps": steps,
            "receipt": receipt.get("state", "missing"),
            "differences": receipt.get("fields", []),
        }


def identity_flags(graph):
    for key, row in graph["context"].items():
        check = row.get("selective", {})
        final = check.get("quality", {}).get("final", check.get("final"))
        if (
            row.get("review")
            or final == "review"
            or row.get("transfer", {}).get("flag")
            or row.get("contact", {}).get("decision") == "review"
        ):
            yield key
    for key, row in graph["inductive"].items():
        if row.get("flag"):
            yield key
    for row in graph["sequences"]:
        if any(value["tail"] for value in row["scores"].values()):
            yield from row["ids"]
    for pattern in graph["patterns"]:
        yield pattern["id"]


def summarize(case, activity, linked, checked):
    graph = case["graph"]
    triggers = {}

    def add(task, ids):
        values = list(dict.fromkeys(ids))
        if values:
            triggers[task] = values

    if case["verification"]["conflicts"]:
        add("reconcile", case["support"])
    if case["verdict"] in ("Impact confirmed", "Impact suspected"):
        add("scope", case["support"])
    rows = list(controls(case))
    add(
        "fulfilment",
        (r["id"] for r in rows if r["receipt"] in ("changed", "ambiguous", "unverified")),
    )
    add("controls", (r["id"] for r in rows if any(s["decision"] == "review" for s in r["steps"])))
    add("archive", (r["id"] for r in rows if any(s["decision"] == "undecided" for s in r["steps"])))
    if checked:
        key = checked["id"]
        if checked["decision"] == "review":
            add("controls", [*triggers.get("controls", []), key])
        elif checked["decision"] == "undecided":
            add("archive", [*triggers.get("archive", []), key])
    add("identity", [*identity_flags(graph), *activity])
    add(
        "model",
        (
            r["id"]
            for r in case["signals"] + case["shape_scores"]
            if r["review"] or r.get("disagree")
        ),
    )
    add(
        "network",
        (
            e["id"]
            for e in case["events"]
            if e["kind"] == "flow" and e["detail"].startswith("Review: ")
        ),
    )
    add("flow", (e["id"] for e in case["events"] if e["id"] in linked))
    priority = (
        "Escalate"
        if case["verdict"] == "Impact confirmed"
        else "Verify"
        if case["verdict"] == "Impact suspected"
        or triggers.keys() & {"reconcile", "controls", "fulfilment"}
        else "Inspect"
        if triggers or case["verdict"] == "Attempted"
        else "Collect"
        if case["verdict"] == "Inconclusive"
        else "Recorded"
    )
    return {
        "case": case["id"],
        "service": case["service"],
        "priority": priority,
        "triggers": triggers,
        "controls": rows,
    }


def validate(agent, case, records, trust):
    # The last check runs independently of planner order, memory and derived annotations.
    expected = decide(sorted(records, key=lambda e: (e.at, e.id)), trust)
    ids = {e.id for e in records}
    read = [k for row in agent["trace"] for k in row["ids"]]
    if (
        agent["case"] != case["id"]
        or agent["outcome"] != expected["verdict"]
        or case["verdict"] != expected["verdict"]
        or agent["citations"] != expected["support"]
        or case["support"] != expected["support"]
        or not set(agent["citations"]) <= ids
        or agent["summary"] != expected["reason"]
        or agent["next"] != expected["next"]
        or set(read) != ids
        or len(read) != len(ids)
        or any(not set(v) <= ids for v in case["brief"]["triggers"].values())
        or (
            expected["verdict"] == "Impact confirmed"
            and not all(expected["verification"]["checks"].values())
        )
    ):
        raise ValueError("Evidence gate failed")


def coverage(report, flow):
    cases = report["cases"]
    contexts = [v for c in cases for v in c["graph"]["context"].values()]
    intents = [v for c in cases for v in c.get("intent", [])]
    checks = [w["check"] for w in report.get("recovery", []) if "check" in w]
    model = report["model"]
    behavior = report["behavior"]
    rows = []

    def track(version, label, n, status=None):
        rows.append(
            {
                "version": "0." + str(version),
                "name": label,
                "count": n,
                "state": status or ("evaluated" if n else "no input"),
            }
        )

    track(1, "Evidence intake", sum(len(c["events"]) for c in cases))
    track(2, "Outcome verification", len(cases))
    track(
        3,
        "Request model scores",
        model.get("scored", 0) + model["shape"].get("scored", 0),
        "degraded" if any(m["state"] != "ready" for m in (model, model["shape"])) else None,
    )
    track(4, "Temporal history", behavior["steps"], behavior["state"])
    graph = behavior["inductive"]
    track(5, "Adaptive graph scores", graph.get("scored", 0), graph["state"])
    track(6, "Identity and device", len(contexts))
    track(7, "Selective verification", sum("selective" in r for r in contexts))
    track(8, "Domain transfer", sum("transfer" in r for r in contexts))
    track(9, "First contact", sum("contact" in r for r in contexts))
    for v, (layer, label) in enumerate(
        zip(
            LAYERS,
            (
                "Action intent",
                "Recipient and mandate",
                "Legitimacy",
                "Coordinated deception",
                "Independent provenance",
                "Transparency",
            ),
            strict=True,
        ),
        10,
    ):
        track(v, label, sum(layer == "intent" or layer in r for r in intents))
    track(16, "Discovered actions", sum(len(w["items"]) for w in report.get("recovery", [])))
    for version, key, label in [
        (17, "assessment", "Adaptive trust"),
        (18, "resolution", "Reserve calibration"),
        (19, "batch", "Few-label batch audit"),
    ]:
        track(version, label, sum(key in check for check in checks))
    track(
        20, "Active flow learning", flow["trained"] if flow else 0, flow["stage"] if flow else None
    )
    return rows


def queue(report):
    counts = Counter(c["brief"]["priority"] for c in report["cases"])
    order = ("Escalate", "Verify", "Inspect", "Collect", "Recorded")
    ranked = sorted(report["cases"], key=lambda c: order.index(c["brief"]["priority"]))
    return dict(counts), [
        {k: c["brief"][k] for k in ("case", "service", "priority")} for c in ranked
    ]


def insights(view):
    """Summarize focused measurements without interpreting any free text."""
    findings = []

    def note(role, text, ids):
        findings.append({"role": role, "text": text, "ids": list(dict.fromkeys(ids))[:6]})

    for label, group in (
        ("Path ensemble", view["signals"]),
        ("Query structure", view["shape_scores"]),
    ):
        if group:
            peak = max(group, key=lambda item: item["score"])
            flagged = sum(r["review"] for r in group)
            note(
                label,
                f"{flagged} of {len(group)} scored requests met the review threshold. Highest score {peak['score']:.3f}.",
                [peak["id"]],
            )
    graph = view["graph"]
    if graph["links"]:
        note(
            "Correlation",
            f"{len(graph['links'])} links to earlier signed records. A shared attribute alone does not establish identity.",
            [r["current"] for r in graph["links"]],
        )
    for key, ctx in graph["context"].items():
        info = ["Context " + ctx["state"]]
        if "contact" in ctx:
            info.append("first contact " + ctx["contact"]["decision"])
        if "selective" in ctx:
            check = ctx["selective"]
            info.append("selective check " + check.get("quality", {}).get("final", check["final"]))
        if "transfer" in ctx:
            info.append("transfer threshold " + ("met" if ctx["transfer"]["flag"] else "not met"))
        if key in graph["inductive"]:
            row = graph["inductive"][key]
            info.append(
                "graph abstained"
                if row["adaptive"] is None
                else f"adaptive score {row['adaptive']:.3f}"
            )
        note("Identity", " · ".join(info), [key])
    for control in view["brief"]["controls"]:
        counts = Counter(s["decision"] for s in control["steps"])
        note(
            "Authorization",
            f"{len(control['steps'])} checks · {counts['review']} for review · {counts['undecided']} unresolved · execution receipt {control['receipt']}",
            [control["id"]],
        )
    return findings
