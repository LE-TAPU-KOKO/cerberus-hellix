"""Policy evaluation independent of advisory model predictions and agent output."""

from collections import defaultdict
from datetime import timedelta

from pydantic import AwareDatetime, TypeAdapter

from .schema import Event
from .trust import registry

POLICY = "hellix/0.2"
ORDER = ["Impact confirmed", "Impact suspected", "Attempted", "Inconclusive", "Blocked", "Benign"]
WINDOW = timedelta(minutes=5)
BINDING = ("trace", "principal", "resource", "operation", "change_id")


def decide(events, trust):
    by = defaultdict(list)
    auth = {}
    for e in events:
        by[e.kind].append(e)
        auth[e.id] = trust.verify(e)
    denied, allowed, actions, effects = by["deny"], by["allow"], by["action"], by["effect"]
    blocks, clears, alerts = by["block"], by["clear"], by["alert"]
    chain = denied + actions + effects
    missing = [
        name
        for name, group in [("Authorization", denied), ("Application", actions), ("Audit", effects)]
        if not group
    ]
    issues = []
    if (
        (blocks and (actions or effects or clears))
        or (clears and (effects or denied))
        or (allowed and denied)
    ):
        issues.append("Contradictory enforcement or authorization records")
    if any(
        len(by[k]) > 1 for k in ("request", "action", "effect", "deny", "allow", "clear", "block")
    ):
        issues.append("Multiple records compete for the same role")
    if events[-1].at - events[0].at > WINDOW:
        issues.append("Transaction exceeds five minutes")
    for key in ("service", *BINDING):
        if len({getattr(e, key) for e in events if getattr(e, key)}) > 1:
            issues.append(f"Conflicting {key}")
    if any(v in ("invalid signature", "wrong scope") for v in auth.values()):
        issues.append("Invalid or mis-scoped signed record")
    complete = not missing and len(chain) == 3
    bound = complete and all(all(getattr(e, k) for k in BINDING) for e in chain)
    ordered = complete and chain[0].at < chain[1].at < chain[2].at
    signed = complete and all(auth[e.id] == "verified" for e in chain)
    independent = signed and len({trust.domain(e) for e in chain}) == 3
    if complete and not ordered:
        issues.append("Denial, action and effect are out of order")
    if signed and not independent:
        issues.append("Signing domains overlap")

    def result(verdict, reason, step, proof):
        return {
            "verdict": verdict,
            "reason": reason,
            "next": step,
            "support": [e.id for e in proof],
            "verification": {
                "profile": "sample" if trust.demo else "local",
                "records": auth,
                "conflicts": issues,
                "missing": missing,
                "checks": {
                    "Complete chain": complete,
                    "Bound identities": bound
                    and not any(i.startswith("Conflicting") for i in issues),
                    "Ordered events": ordered,
                    "Valid signatures": signed,
                    "Independent domains": independent,
                    "No conflicts": not issues,
                },
            },
        }

    if issues:
        return result(
            "Inconclusive",
            " · ".join(issues) + ".",
            "Reconcile the original records before relying on this association.",
            events,
        )
    if bound and ordered and independent:
        return result(
            "Impact confirmed",
            "Three signed sources link a denied operation to an application action and a committed state change.",
            "Verify the affected resource and review the scope of the change.",
            chain,
        )
    if effects and denied:
        step = (
            "Obtain the matching signed application action."
            if not actions
            else "Supply complete trace, principal, operation, resource and change identifiers."
            if not bound
            else "Verify the collector keys for all three sources."
        )
        return result(
            "Impact suspected",
            "A denial and a change are reported, but the verification chain is incomplete.",
            step,
            chain,
        )
    if blocks or clears:
        e = (blocks or clears)[0]
        if auth[e.id] != "verified":
            return result(
                "Inconclusive",
                "The reported disposition has no verified source.",
                "Verify the original collector and its signature.",
                [e],
            )
        if blocks:
            return result(
                "Blocked",
                "A signed gateway record confirms intervention for this transaction.",
                "Check for related transactions.",
                blocks,
            )
        return result(
            "Benign",
            "A signed analyst decision clears this transaction.",
            "Reopen if contradictory evidence arrives.",
            clears,
        )
    if alerts:
        return result(
            "Attempted",
            "A detector flagged this transaction. No verified impact has been established.",
            "Check the matching audit record."
            if actions
            else "Request the gateway decision and application trace.",
            alerts,
        )
    return result(
        "Inconclusive",
        "The available records establish neither an unauthorized change nor a benign outcome.",
        "Check authorization and application records."
        if effects
        else "Request a detector assessment or an analyst review.",
        events,
    )


def analyze(events: list[Event], hidden=(), until=None, *, trust=None):
    trust = trust or registry()
    limit = TypeAdapter(AwareDatetime).validate_python(until) if until is not None else None
    groups = defaultdict(list)
    for e in sorted(events, key=lambda x: (x.at, x.id)):
        if e.source not in hidden and (limit is None or e.at <= limit):
            groups[e.transaction].append(e)
    cases = [
        {
            "id": key,
            "service": group[0].service,
            **decide(group, trust),
            "events": [e.public() for e in group],
        }
        for key, group in groups.items()
    ]
    cases.sort(key=lambda c: ORDER.index(c["verdict"]))
    return {"policy": POLICY, "cases": cases}
