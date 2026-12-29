"""First-contact evidence. Local signature validation only. No authentication actions."""

import base64
import hashlib
import json
from collections import Counter
from datetime import timedelta
from itertools import groupby

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .context import BINDING, verify


def proof_message(login, asset, challenge):
    if login.operation != "login" or not all(getattr(login, k) for k in BINDING):
        raise ValueError("Incomplete login binding")
    request = {k: getattr(login, k) for k in BINDING}
    request.update(at=login.at.isoformat(), asset=asset, challenge=challenge)
    return b"hellix/contact-proof/v1\n" + json.dumps(
        request, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


def possession(e, trust):
    p = e.provenance
    try:
        raw = base64.b64decode(p.public_key, validate=True)
        if any(key.public_bytes_raw() == raw for _, key in trust.pins.values()):
            return None
        key = Ed25519PublicKey.from_public_bytes(raw)
        key.verify(base64.b64decode(p.proof, validate=True), proof_message(e, p.asset, p.challenge))
        return hashlib.sha256(raw).hexdigest()
    except (ValueError, InvalidSignature):
        return None


def lifecycle(a, now):
    if not a.complete:
        return None
    active = False
    previous = None
    change = None
    recovery = None
    for item in a.history:
        if item.at > a.observed or (previous and item.at <= previous):
            return None
        if item.action == "bind" and active:
            return None
        if item.action in ("revoke", "renew") and not active:
            return None
        if item.action in ("bind", "recover"):
            change = item.at
        if item.action == "recover":
            recovery = item.at
        previous = item.at
        active = item.action != "revoke"
    age = int((now - change).total_seconds()) if change else None
    return {
        "binding": "active" if active else "revoked" if previous else "absent",
        "age_seconds": age,
        "recent_recovery": bool(recovery and now - recovery < timedelta(days=1)),
        "changes": len(a.history),
    }


def relationship(a, user, now):
    if not a.complete:
        return None
    memberships = set()
    assets = set()
    direct = False
    for grant in a.edges:
        if grant.start > a.observed or (grant.end and grant.end <= grant.start):
            return None
        if grant.end and grant.end <= now:
            continue
        if grant.kind == "membership" and grant.subject == user:
            memberships.add(grant.target)
        if grant.kind == "allocation" and grant.target == a.asset:
            assets.add(grant.subject)
        if grant.kind == "assignment" and grant.subject == user and grant.target == a.asset:
            direct = True
    if direct:
        return "direct", [user, a.asset]
    if memberships & assets:
        return "team", [user, min(memberships & assets), a.asset]
    return "absent", []


def assess(e, trust):
    result = {"decision": "undecided", "stage": "unverified", "reason": "invalid login"}
    if (
        e.kind not in ("allow", "deny")
        or e.operation != "login"
        or trust.verify(e) != "verified"
        or not all(getattr(e, k) for k in BINDING)
    ):
        return result
    claims = {
        "provenance": e.provenance,
        "enrollment": e.enrollment,
        "relationships": e.relationships,
    }
    checks = {k: verify(e, v, trust) for k, v in claims.items()}
    result["checks"] = checks
    p = e.provenance
    if checks["provenance"] != "verified":
        return dict(result, reason="provenance " + checks["provenance"])
    if trust.domain(p) == trust.domain(e):
        return dict(result, reason="shared trust domain")
    fingerprint = possession(e, trust)
    if not fingerprint:
        return dict(result, reason="invalid device proof")
    result.update(stage="possession", appraisal=p.appraisal, proof=True)
    domains = {trust.domain(e), trust.domain(p)}
    for name in ("enrollment", "relationships"):
        if checks[name] != "verified":
            return dict(result, reason=name + " " + checks[name])
        claim = claims[name]
        domain = trust.domain(claim)
        if domain in domains:
            return dict(result, reason="shared trust domain")
        domains.add(domain)
        if claim.asset != p.asset or claim.fingerprint != fingerprint:
            return dict(result, reason="asset or key disagreement")
        if name == "enrollment":
            life = lifecycle(claim, e.at)
            if life is None:
                return dict(result, reason="incomplete or inconsistent history")
            result.update(
                life,
                stage="enrolled",
                timeline=[{"action": h.action, "at": h.at.isoformat()} for h in claim.history],
            )
    relation = relationship(e.relationships, e.principal, e.at)
    if relation is None:
        return dict(result, reason="incomplete or inconsistent history")
    kind, path = relation
    result.update(stage="linked", relationship=kind, path=path, reason="evidence linked")
    return result


def decide(row, mode="full"):
    if mode not in ("proof", "enrollment", "full"):
        raise ValueError("Unknown evidence screen")
    if (
        row["stage"] == "unverified"
        or (mode == "full" and row["stage"] != "linked")
        or (mode == "enrollment" and row["stage"] == "possession")
    ):
        return row
    if row["appraisal"] == "failed":
        return dict(row, decision="review", reason="negative device appraisal")
    if mode == "proof":
        return dict(row, reason="possession alone")
    if row["binding"] == "revoked":
        return dict(row, decision="review", reason="enrollment revoked")
    if mode == "enrollment":
        return dict(row, reason="relationship withheld")
    if row["relationship"] == "absent":
        if row["binding"] == "absent" or row["age_seconds"] < 86400 or row["recent_recovery"]:
            return dict(row, decision="review", reason="no grant and no established binding")
        return dict(row, reason="no current grant")
    if row["binding"] != "active" or row["appraisal"] != "accepted":
        return dict(row, reason="insufficient positive evidence")
    if row["recent_recovery"]:
        return dict(row, reason="recovery within 24 hours")
    return dict(
        row, decision="supported", reason="active binding and " + row["relationship"] + " grant"
    )


def replay(records, trust):
    """Service-scoped replay protection inside a snapshot. No implicit trust-on-first-use."""
    logins = sorted(
        (
            e
            for e in records
            if e.operation == "login" and e.kind in ("allow", "deny") and e.principal and e.origin
        ),
        key=lambda e: e.at,
    )
    history = {}
    used = set()
    seen = set()
    for _, group in groupby(logins, key=lambda e: e.at.replace(microsecond=0)):
        pending = []
        counts = Counter()
        snapshots = {}
        for e in group:
            if trust.verify(e) != "verified":
                continue
            row = assess(e, trust)
            nonce = (e.service, e.provenance.challenge) if row.get("proof") else None
            if nonce:
                counts[nonce] += 1
            row["first"] = (e.service, e.principal) not in seen
            key = None
            if row["stage"] in ("linked", "enrolled"):
                key = (e.service, e.principal, e.enrollment.asset, e.enrollment.fingerprint)
                snapshots.setdefault(key, set()).add(e.enrollment.history)
            pending.append((e, row, nonce, key))
        advancing = {}
        for e, row, nonce, key in pending:
            if nonce and (nonce in used or counts[nonce] > 1):
                row = {
                    "first": row["first"],
                    "stage": "unverified",
                    "decision": "undecided",
                    "reason": "repeated challenge",
                }
            elif key:
                current = e.enrollment.history
                prior = history.get(key, ())
                if len(snapshots[key]) > 1 or current[: len(prior)] != prior:
                    row = {
                        "first": row["first"],
                        "stage": "unverified",
                        "decision": "undecided",
                        "reason": "conflicting enrollment history",
                    }
                else:
                    advancing[key] = current
            yield e, row
            seen.add((e.service, e.principal))
        history.update(advancing)
        used.update(counts)


def annotate(records, cases, trust):
    if not any(e.provenance or e.enrollment or e.relationships for e in records):
        return
    views = {c["id"]: c["graph"]["context"] for c in cases}
    for e, row in replay(records, trust):
        views[e.transaction][e.id]["contact"] = decide(row)
