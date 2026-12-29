"""Shadow-only pre-login context. Claims are bound to a single login and to their role."""

import base64
import json
from collections import defaultdict
from datetime import timedelta
from itertools import groupby

from cryptography.exceptions import InvalidSignature

from .schema import (
    CheckAssertion,
    DeviceAssertion,
    DirectoryAssertion,
    EnrollmentAssertion,
    ProvenanceAssertion,
    RelationshipAssertion,
)

MAX_AGE = timedelta(minutes=5)
ROLES = {
    DirectoryAssertion: "Directory",
    DeviceAssertion: "Device",
    CheckAssertion: "Verification",
    ProvenanceAssertion: "Provenance",
    EnrollmentAssertion: "Enrollment",
    RelationshipAssertion: "Relationships",
}
BINDING = ("service", "id", "transaction", "trace", "principal", "origin", "operation")


def claim_message(login, claim):
    if login.operation != "login" or not all(getattr(login, k) for k in BINDING):
        raise ValueError("Expected a login with a complete request binding")
    payload = {
        "role": ROLES[type(claim)],
        "request": {k: getattr(login, k) for k in BINDING},
        "assertion": claim.model_dump(mode="json", exclude={"signature"}, exclude_none=True),
    }
    if isinstance(claim, (ProvenanceAssertion, EnrollmentAssertion, RelationshipAssertion)):
        payload["request"]["at"] = login.at.isoformat()
    return b"hellix/login-context/v1\n" + json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


def verify(login, claim, trust):
    if claim is None:
        return "missing"
    if not claim.signature or claim.issuer not in trust.pins:
        return "untrusted issuer or unsigned"
    pin, key = trust.pins[claim.issuer]
    if (pin.source, pin.service) != (ROLES[type(claim)], login.service):
        return "wrong scope"
    try:
        key.verify(base64.b64decode(claim.signature, validate=True), claim_message(login, claim))
    except (InvalidSignature, ValueError):
        return "invalid binding or signature"
    if not claim.observed <= claim.issued < login.at < claim.expires:
        return "outside validity window"
    if login.at - claim.observed > MAX_AGE:
        return "stale"
    if isinstance(claim, DirectoryAssertion) and claim.created > claim.observed:
        return "invalid creation time"
    return "verified"


def contributions(
    *,
    age=None,
    precise=True,
    privileged=None,
    weak=None,
    mismatch=None,
    managed=None,
    compliant=None,
    others=None,
):
    """Missing data contributes no points. Keep explanations identical in the lab and Studio."""
    identity = {}
    device = {}
    if age is not None and 0 <= age <= 86400:
        identity["Account at most one day old"] = 1
        if precise and age <= 60:
            identity["Created within the last minute"] = 2
    if privileged:
        identity["Privileged account"] = 1
        if weak:
            identity["Weak factor on privileged account"] = 2
    if mismatch:
        device["Device binding mismatch"] = 2
    if managed is False:
        device["Unmanaged device"] = 1
    if compliant is False:
        device["Noncompliant device"] = 1
    if others:
        device["Other accounts on this origin"] = 3 if others >= 3 else 1
    return identity, device


def combine(reasons, graph_flag):
    points = dict(reasons)
    if graph_flag:
        points["Unusual graph interaction"] = 1
    return {"points": sum(points.values()), "reasons": points}


def assess(login, trust):
    checks = {
        "directory": verify(login, login.directory, trust),
        "device": verify(login, login.device, trust),
    }
    if "verified" != trust.verify(login):
        return {**checks, "state": "unverified login"}
    if any(v != "verified" for v in checks.values()):
        return {**checks, "state": "incomplete"}
    if len({trust.domain(x) for x in (login, login.directory, login.device)}) < 3:
        return {**checks, "state": "shared trust domain"}
    if (
        login.device.binding == "unknown"
        and login.device.managed is None
        and login.device.compliant is None
    ):
        return {**checks, "state": "unknown device posture"}
    return {**checks, "state": "verified"}


def annotate(records, cases, trust):
    views = {c["id"]: c["graph"] for c in cases}
    for graph in views.values():
        graph["context"] = {}
    users = defaultdict(set)
    seen = set()
    logins = sorted(
        (
            e
            for e in records
            if e.operation == "login" and e.kind in ("allow", "deny") and e.principal and e.origin
        ),
        key=lambda e: e.at,
    )
    for _, group in groupby(logins, key=lambda e: e.at.replace(microsecond=0)):
        pending = []
        for e in group:
            view = views[e.transaction]
            row = assess(e, trust)
            view["context"][e.id] = row
            if row["state"] != "unverified login":
                row["first"] = (e.service, e.principal) not in seen
                pending.append((e, row))
            if row["state"] != "verified":
                continue
            ids = users[e.service, e.origin]
            others = len(ids) - int(e.principal in ids)
            d = e.directory
            v = e.device
            age = (e.at - d.created).total_seconds()
            identity, device = contributions(
                age=age,
                privileged=d.privileged,
                weak=d.factor == "weak",
                mismatch=v.binding == "mismatch",
                managed=v.managed,
                compliant=v.compliant,
                others=others,
            )
            graph = view["inductive"].get(e.id, {})
            # Cohort fallback is a different graph and is never a device-specific flag.
            flag = (
                graph.get("flag") if graph.get("context") in ("known origin", "returning") else None
            )
            result = combine({**identity, **device}, flag)
            row.update(
                result,
                others=others,
                graph_flag=flag,
                age_seconds=int(age),
                review=result["points"] >= 3,
                directory_issuer=d.issuer,
                device_issuer=v.issuer,
                privileged=d.privileged,
                factor=d.factor,
                binding=v.binding,
                managed=v.managed,
                compliant=v.compliant,
            )
        for e, row in pending:
            seen.add((e.service, e.principal))
            if row["state"] == "verified":
                users[e.service, e.origin].add(e.principal)
