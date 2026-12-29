"""Verify evidence of a purchase's purpose independently of approval and execution."""

from collections import Counter
from itertools import combinations, groupby

from . import business
from .deception import caution

SOURCES = ("demand", "standing", "callback")
MODES = ("baseline", "demand", "corroborated", "full")


def inspect(e, base, login, trust):
    result = {"checks": {}, "conflicts": {}, "signals": [], "overlap": []}
    if base["decision"] != "supported":
        return result
    b = e.intent.business
    m = b.mandate
    doc = business.mandate_digest(m)
    witnesses = {}
    checks = result["checks"]
    for name in (*SOURCES, "communication"):
        claim = getattr(b.evidence, name, None)
        state = business.current(e, claim, login, trust)
        if state == "verified" and claim.digest != doc:
            state = "wrong mandate"
        if state != "verified":
            checks[name] = state
            continue
        if name == "communication":
            result["signals"] = sorted(set(claim.signals))
            checks[name] = "caution" if caution(claim.signals) else "observed"
            continue
        if claim.actor == e.principal or set(claim.roots) & {
            b.order,
            m.issuer,
            e.intent.consent.approval,
            doc,
        }:
            checks[name] = "dependent origin"
            continue
        prior = {"demand": "recorded", "standing": "enrolled", "callback": "established"}[name]
        if getattr(claim, prior) >= m.observed:
            checks[name] = "established too late"
            continue
        if name == "standing" and claim.supplier != b.supplier:
            checks[name] = "wrong supplier"
            continue
        if name == "demand":
            # A signed allow still uses the claimed requisition when another witness shares its source.
            result["requisition"] = claim.requisition
        witnesses[name] = claim

    # Two signatures copying one upstream record do not supply two observations.
    for (a, x), (bname, y) in combinations(witnesses.items(), 2):
        if x.actor == y.actor or set(x.roots) & set(y.roots):
            result["overlap"].append([a, bname])
            checks[a] = checks[bname] = "shared evidence"
    for name, claim in witnesses.items():
        if name in checks:
            continue
        if name == "demand":
            state = claim.state
            if state == "approved" and (
                claim.supplier != b.supplier or claim.terms != e.intent.requested
            ):
                state = "scope mismatch"
            if state in ("scope mismatch", "cancelled", "disputed"):
                result["conflicts"][name] = "requisition " + state
        elif name == "standing":
            state = claim.state
            if state in ("suspended", "closed"):
                result["conflicts"][name] = "supplier " + state
        else:
            state = claim.result
            if state == "denied":
                result["conflicts"][name] = "known contact denied payment"
        checks[name] = state
    return result


def decide(base, findings, mode="full"):
    if mode not in MODES:
        raise ValueError("Invalid verification mode")

    def verdict(d, r):
        return {
            "decision": d,
            "reason": r,
            "possible_deception": d == "review" and base["decision"] == "supported",
        }

    if mode == "baseline" or base["decision"] != "supported":
        return verdict(base["decision"], base["reason"])
    required = SOURCES[:1] if mode == "demand" else SOURCES
    for name in required:
        if name in findings["conflicts"]:
            return verdict("review", findings["conflicts"][name])
    checks = findings["checks"]
    for name, positive in zip(
        required, ("approved", "active", "confirmed")[: len(required)], strict=True
    ):
        if checks[name] != positive:
            return verdict("undecided", name + " " + checks[name])
    if mode == "full" and checks["communication"] not in ("observed", "missing", "caution"):
        return verdict("undecided", "unverified communication")
    if mode == "full" and checks["communication"] == "caution":
        return verdict("undecided", "communication needs review")
    return verdict(
        "supported", "independent evidence agrees" if mode != "demand" else "requisition agrees"
    )


def evaluate_rows(records, trust):
    by_id = {e.id: e for e in records}
    consumed = set()
    for _, group in groupby(business.evaluate_rows(records, trust), key=lambda x: x[0].at):
        pending = []
        counts = Counter()
        for e, row, receipt in group:
            key = None
            if "business" in row:
                findings = inspect(e, row["business"], by_id.get(row.get("login")), trust)
                row["legitimacy"] = findings
                if "requisition" in findings:
                    key = (e.service, findings["requisition"])
                    counts[key] += 1
            pending.append((e, row, receipt, key))
        for e, row, receipt, key in pending:
            if "legitimacy" in row:
                findings = row["legitimacy"]
                if (
                    key is not None
                    and findings["checks"]["demand"] != "shared evidence"
                    and (key in consumed or counts[key] > 1)
                ):
                    findings["conflicts"]["demand"] = "requisition reused"
                findings.update(decide(row["business"], findings))
            yield e, row, receipt
        consumed.update(counts)
