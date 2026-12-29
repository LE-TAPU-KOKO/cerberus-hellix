"""Read-only investigation. A planner may order reads, never set a verdict."""

import os
from hashlib import sha256

from ..engine import POLICY, decide
from ..trust import message
from .planner import choose, local_choice

ROLES = {
    "Continuity": "Session analyst",
    "Authorization": "Policy analyst",
    "Application": "Application analyst",
    "Audit": "Audit reviewer",
    "Gateway": "Gateway analyst",
    "Review": "Review analyst",
    "Network": "Network analyst",
    "Detection": "Detection analyst",
}


def impact_without_source(events, trust, baseline):
    outcomes = []
    for source in sorted({e.source for e in events}):
        kept = [e for e in events if e.source != source]
        alternate = decide(kept, trust)["verdict"] if kept else "No evidence"
        if alternate != baseline:
            outcomes.append(
                {
                    "source": source,
                    "outcome": alternate,
                    "ids": [e.id for e in events if e.source == source],
                }
            )
    return outcomes


def investigate_case(events, trust, *, budget=7, provider=None, require_chain=False):
    if not events or len(events) > 250 or len({e.transaction for e in events}) != 1:
        raise ValueError("Investigate one transaction with 1–250 observations.")
    if type(budget) is not int or not 1 <= budget <= len(ROLES):
        raise ValueError("Choose a budget of 1–8 source reads.")
    ordered = sorted(events, key=lambda e: (e.at, e.id))
    if len({e.id for e in events}) != len(events):
        raise ValueError("Duplicate evidence")
    if provider is None and os.environ.get("HELLIX_OLLAMA_MODEL"):
        provider = local_choice
    remaining = {e.source for e in ordered}
    if require_chain:
        remaining.update(("Authorization", "Application", "Audit"))
    empty = []
    trace = []
    observed = []
    transitions = []
    calls = 0
    while remaining and len(trace) < budget:
        source, mode = choose(remaining, observed, provider if calls < 2 else None)
        if mode != "offline":
            calls += 1
        if mode == "fallback":
            provider = None
        batch = [e for e in ordered if e.source == source]
        observed.extend(batch)
        observed.sort(key=lambda e: (e.at, e.id))
        remaining.remove(source)
        trace.append(
            {
                "role": ROLES[source],
                "tool": source,
                "planner": mode,
                "result": "found" if batch else "empty",
                "ids": [e.id for e in batch],
                "verified": sum(trust.verify(e) == "verified" for e in batch),
            }
        )
        if not batch:
            empty.append(source)
            continue
        decision = decide(observed, trust)
        if not transitions or transitions[-1]["outcome"] != decision["verdict"]:
            transitions.append(
                {
                    "after": len(trace),
                    "outcome": decision["verdict"],
                    "support": decision["support"],
                }
            )
    material = b"\n".join(message(e) + b" " + (e.signature or "").encode() for e in ordered)
    scope = {
        "case": ordered[0].transaction,
        "digest": sha256(material).hexdigest(),
        "profile": "sample" if trust.demo else "local",
        "policy": POLICY,
        "budget": budget,
        "require_chain": require_chain,
    }
    # Never return a provisional conclusion from a partial investigation.
    if remaining:
        return {
            **scope,
            "state": "budget exhausted",
            "trace": trace,
            "unread": sorted(remaining),
            "empty": empty,
            "calls": calls,
            "next": "Increase the source budget before relying on a decision.",
        }
    if empty:
        return {
            **scope,
            "state": "missing evidence",
            "empty": empty,
            "trace": trace,
            "calls": calls,
            "next": "Request the missing source records. No conclusion issued.",
        }
    verdict = decision["verdict"]
    changes = impact_without_source(observed, trust, verdict)
    ids = {e.id for e in observed}
    citations = decision["support"]
    if (
        not citations
        or not set(citations) <= ids
        or (verdict == "Impact confirmed" and not all(decision["verification"]["checks"].values()))
    ):
        raise ValueError("The evidence gate rejected the report.")
    # The report is derived from validated predicates. Free text is never interpreted as instructions.
    return {
        **scope,
        "state": "complete",
        "outcome": verdict,
        "summary": decision["reason"],
        "next": decision["next"],
        "citations": citations,
        "trace": trace,
        "changes": changes,
        "challenge": {
            "conflicts": decision["verification"]["conflicts"],
            "missing": decision["verification"]["missing"],
            "sensitive_to": [x["source"] for x in changes],
        },
        "transitions": transitions,
        "calls": calls,
        "priority": {
            "Impact confirmed": "Escalate",
            "Impact suspected": "Verify",
            "Blocked": "Review related activity",
            "Attempted": "Investigate",
            "Inconclusive": "Collect evidence",
            "Benign": "Reviewed",
        }[verdict],
    }
