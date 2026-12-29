"""Action-specific evidence replay. Outputs cannot grant access, issue payments or alter verdicts."""

import base64
import hashlib
import json
from collections import Counter, defaultdict
from datetime import timedelta
from itertools import groupby

from cryptography.exceptions import InvalidSignature

from . import contact
from .schema import (
    Assurance,
    Callback,
    Communication,
    Confirmation,
    Demand,
    Lineage,
    MandateStatus,
    OrganizationMap,
    Ownership,
    Permission,
    SessionRef,
    Standing,
    Witness,
)

ROLES = {
    Confirmation: "Confirmation",
    Permission: "Permission",
    MandateStatus: "Mandates",
    Ownership: "Payee",
    Demand: "Demand",
    Standing: "Standing",
    Callback: "Callback",
    Communication: "Communication",
    OrganizationMap: "Organization",
    Assurance: "Assurance",
    Lineage: "Lineage",
}
SESSION_TTL = timedelta(minutes=10)
PULSE_TTL = timedelta(seconds=60)
CLAIM_TTL = timedelta(minutes=5)


def reference(login):
    raw = json.dumps(
        login.model_dump(mode="json", exclude_none=True), sort_keys=True, separators=(",", ":")
    ).encode()
    return SessionRef(login=login.id, digest=hashlib.sha256(raw).hexdigest())


def claim_bytes(e, claim):
    if not e.intent or e.kind not in ("allow", "deny") or not all((e.trace, e.principal, e.origin)):
        raise ValueError("Expected a scoped authorization")
    scope = {
        k: getattr(e, k) for k in ("service", "transaction", "trace", "id", "principal", "origin")
    }
    business = e.intent.business
    if business:
        scope.update(order=business.order, supplier=business.supplier)
    if isinstance(
        claim, (MandateStatus, Ownership, Witness, Communication, OrganizationMap, Assurance)
    ):
        if not business:
            raise ValueError("Business context required")
        scope.update(requested=e.intent.requested.model_dump(), checkpoint=e.intent.checkpoint)
    # Fresh independent checks are bound to the actual approval, including its signature.
    if isinstance(claim, (Witness, Communication, OrganizationMap, Assurance)):
        if not e.intent.consent or not e.intent.consent.signature:
            raise ValueError("Signed confirmation required")
        scope["approval_signature"] = e.intent.consent.signature
    if isinstance(claim, (OrganizationMap, Assurance)):
        evidence = business.evidence
        if not evidence:
            raise ValueError("Expected witness signatures")
        scope["witnesses"] = {}
        for name in ("demand", "standing", "callback"):
            witness = getattr(evidence, name)
            if not witness or not witness.signature:
                raise ValueError("Missing signed witness")
            scope["witnesses"][name] = witness.signature
    data = {
        "role": ROLES[type(claim)],
        "scope": scope,
        "session": e.intent.session.model_dump(),
        "claim": claim.model_dump(mode="json", exclude={"signature"}),
    }
    return b"hellix/intent/v1\n" + json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def verify(e, claim, trust, login):
    if not claim:
        return "missing"
    if not claim.signature or claim.issuer not in trust.pins:
        return "untrusted"
    pin, key = trust.pins[claim.issuer]
    if pin.service != e.service or pin.source != ROLES[type(claim)]:
        return "wrong scope"
    try:
        key.verify(base64.b64decode(claim.signature, validate=True), claim_bytes(e, claim))
    except (ValueError, InvalidSignature):
        return "invalid signature"
    if (
        not login.at < claim.observed <= claim.issued < e.at < claim.expires
        or e.at - claim.observed > CLAIM_TTL
    ):
        return "outside validity window"
    return "verified"


def correct_unit(t):
    return {
        "pay": t.unit in ("INR-paise", "USD-cents", "EUR-cents"),
        "export": t.unit == "rows",
        "grant": t.unit == "permissions",
    }[t.verb]


def differences(expected, actual):
    return [k for k, v in expected.model_dump().items() if getattr(actual, k) != v]


def same_actor(login, e):
    return (login.service, login.principal, login.origin) == (e.service, e.principal, e.origin)


def unavailable(reason):
    return {"decision": "undecided", "reason": reason}


def assess(e, trust, session, pulse, spent, position):
    if trust.verify(e) != "verified" or not e.trace or e.signal or e.receipt:
        return unavailable("invalid authorization record")
    if session is None:
        return unavailable("missing signed login")
    login, prior, domains = session
    a = e.intent
    if (
        prior != "supported"
        or not same_actor(login, e)
        or login.kind != "allow"
        or e.issuer != login.issuer
        or e.at >= login.at + SESSION_TTL
        # Contact replay resolves concurrent login evidence in one-second batches.
        or login.at.replace(microsecond=0) >= e.at.replace(microsecond=0)
    ):
        return unavailable("login unavailable or expired")
    if not correct_unit(a.requested) or (e.operation, e.resource) != (
        a.requested.verb,
        a.requested.resource,
    ):
        return unavailable("inconsistent action fields")
    row = {
        "login": login.id,
        "contact": prior,
        "requested": a.requested.model_dump(),
        "spent": spent,
        "decision": "undecided",
        "reason": "incomplete evidence",
        "checks": {},
    }
    seen = set(domains)
    for key, claim in (("consent", a.consent), ("permission", a.permission)):
        state = verify(e, claim, trust, login)
        if state == "verified":
            domain = trust.domain(claim)
            if domain in seen:
                state = "shared trust domain"
            seen.add(domain)
        row["checks"][key] = state
    if row["checks"]["consent"] == "verified":
        row["confirmed"] = a.consent.terms.model_dump()
        row["consent_delta"] = differences(a.consent.terms, a.requested)
        row["consent"] = a.consent.decision
    if row["checks"]["permission"] == "verified":
        g = a.permission
        row.update(
            policy=g.policy,
            maximum=g.maximum,
            limit=g.session_limit,
            permission=g.decision,
            policy_delta=differences(g.target, a.requested),
        )
    state = "missing"
    if pulse:
        signal, bad = pulse
        row.update(checkpoint=signal.id, sequence=signal.signal.sequence)
        if trust.domain(signal) in seen:
            state = "shared trust domain"
        elif bad:
            state = bad
        elif signal.signal.sequence != position:
            state = "action history gap"
        elif (signal.id, signal.transaction, signal.trace) != (
            a.checkpoint,
            e.transaction,
            e.trace,
        ):
            state = "checkpoint mismatch"
        elif not signal.at < e.at <= signal.at + PULSE_TTL:
            state = "stale checkpoint"
        else:
            state = signal.signal.state
    row["checks"]["continuity"] = state
    row["denied"] = e.kind == "deny"
    return row


def screen(row, mode="continuous"):
    if mode not in ("contact", "confirmation", "policy", "continuous"):
        raise ValueError("Unknown intent policy")
    if "contact" not in row:
        return row

    def verdict(reason, decision="undecided"):
        return dict(row, decision=decision, reason=reason)

    if mode == "contact":
        return verdict("device and grant only", "supported")
    checks = row["checks"]
    if mode == "continuous" and checks["continuity"] in (
        "revoked",
        "credential_changed",
        "device_changed",
    ):
        return verdict("session invalidated", "review")
    if checks["consent"] != "verified":
        return verdict("confirmation " + checks["consent"])
    if row["consent"] == "declined":
        return verdict("explicitly declined", "review")
    if row["consent"] != "confirmed":
        return verdict("confirmation unknown")
    if row["consent_delta"]:
        return verdict("confirmed terms differ", "review")
    if mode == "confirmation":
        return verdict("confirmed terms match", "supported")
    if checks["permission"] != "verified":
        return verdict("permission " + checks["permission"])
    if row["permission"] == "deny":
        return verdict("policy denies action", "review")
    if row["permission"] != "permit":
        return verdict("permission unknown")
    if row["policy_delta"] or row["requested"]["quantity"] > row["maximum"]:
        return verdict("outside action scope", "review")
    if mode == "policy":
        return verdict("within individual scope", "supported")
    if row["duplicate"]:
        return verdict("approval reused", "review")
    if row["simultaneous"]:
        return verdict("ambiguous order")
    if checks["continuity"] != "active":
        return verdict(checks["continuity"])
    if row["spent"] + row["requested"]["quantity"] > row["limit"]:
        return verdict("session limit exceeded", "review")
    if row["denied"]:
        return verdict("authorization denied")
    return verdict("all checks agree", "supported")


def pulse_state(event, previous):
    """Terminal states persist even when a later active signal arrives."""
    s = event.signal
    if previous:
        _old, bad = previous
        if bad in ("revoked", "credential_changed", "device_changed"):
            return previous
    if s.state in ("revoked", "credential_changed", "device_changed"):
        return event, s.state
    if previous and previous[1]:
        return previous
    if s.sequence != (1 if not previous else previous[0].signal.sequence + 1):
        return event, "signal sequence gap"
    return event, None


def replay(records, trust):
    if len({e.id for e in records}) != len(records):
        raise ValueError("Duplicate evidence ID")
    sessions = {}
    for e, row in contact.replay(records, trust):
        if row["stage"] == "linked":
            sessions[reference(e)] = (
                e,
                contact.decide(row)["decision"],
                {trust.domain(c) for c in (e, e.provenance, e.enrollment, e.relationships)},
            )
    pulses = {}
    used = set()
    positions = Counter()
    spend = Counter()
    seen = set()
    for _, block in groupby(sorted(records, key=lambda e: e.at), key=lambda e: e.at):
        pending = []
        updates = defaultdict(list)
        approvals = Counter()
        concurrent = Counter()
        for e in block:
            if e.kind == "session" and e.signal and not (e.intent or e.receipt):
                ref = e.signal.session
                session = sessions.get(ref)
                if (
                    session
                    and e.at > session[0].at
                    and same_actor(session[0], e)
                    and trust.verify(e) == "verified"
                    and trust.domain(e) not in session[2]
                ):
                    updates[ref].append(e)
            elif e.intent and e.kind in ("allow", "deny"):
                a = e.intent
                slot = (a.session, a.requested.verb, a.requested.unit)
                actor = (e.service, e.principal)
                row = assess(
                    e,
                    trust,
                    sessions.get(a.session),
                    pulses.get(a.session),
                    spend[slot],
                    positions[a.session] + 1,
                )
                row["first"] = actor not in seen
                key = None
                if row.get("consent") == "confirmed":
                    key = (e.service, a.consent.approval)
                    approvals[key] += 1
                if "contact" in row:
                    concurrent[a.session] += 1
                pending.append((e, row, actor, key, slot))
        for e, row, actor, key, slot in pending:
            ref = e.intent.session
            if "contact" in row:
                positions[ref] += 1
                row["duplicate"] = key is not None and (key in used or approvals[key] > 1)
                row["simultaneous"] = concurrent[ref] > 1 or ref in updates
                if e.kind == "allow":
                    spend[slot] += e.intent.requested.quantity
            if trust.verify(e) == "verified":
                seen.add(actor)
            yield e, row
        used.update(approvals)
        for ref, events in updates.items():
            previous = pulses.get(ref)
            for e in sorted(events, key=lambda v: v.id):
                previous = pulse_state(e, previous)
            if len(events) > 1 and previous[1] is None:
                previous = (previous[0], "ambiguous signals")
            pulses[ref] = previous


def reconcile(e, receipts, trust):
    if not receipts:
        return {"state": "missing"}
    if len(receipts) != 1:
        return {"state": "ambiguous"}
    r = receipts[0]
    if (
        not r.receipt
        or r.kind != "effect"
        or r.intent
        or r.signal
        or trust.verify(r) != "verified"
        or trust.verify(e) != "verified"
        or any(
            pin.service == e.service and pin.source != "Audit" and pin.domain == trust.domain(r)
            for pin, _ in trust.pins.values()
        )
        or not same_actor(e, r)
        or (r.transaction, r.trace) != (e.transaction, e.trace)
        or not e.at < r.at <= e.at + timedelta(minutes=5)
        or r.receipt.session != e.intent.session
        or r.receipt.authorization != e.id
        or (r.operation, r.resource) != (r.receipt.executed.verb, r.receipt.executed.resource)
        or not correct_unit(r.receipt.executed)
    ):
        return {"state": "unverified"}
    delta = differences(e.intent.requested, r.receipt.executed)
    return {
        "state": "changed" if delta else "matched",
        "fields": delta,
        "executed": r.receipt.executed.model_dump(),
        "id": r.id,
    }


def audit(records, trust):
    effects = defaultdict(list)
    for e in records:
        if e.receipt:
            effects[e.receipt.authorization].append(e)
    for e, row in replay(records, trust):
        yield e, screen(row), reconcile(e, effects[e.id], trust)
