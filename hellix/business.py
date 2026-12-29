"""Independent business evidence. Read-only review of confirmed payments, never enforcement."""

import base64
import hashlib
import json
from collections import Counter
from datetime import timedelta
from itertools import groupby

from cryptography.exceptions import InvalidSignature

from . import intent


def mandate_bytes(m):
    body = m.model_dump(mode="json", exclude={"signature"})
    return b"hellix/mandate/v1\n" + json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def mandate_digest(m):
    return hashlib.sha256(mandate_bytes(m)).hexdigest()


def independent(trust, claim):
    pin = trust.pins[claim.issuer][0]
    return not any(
        p.service == pin.service and p.domain == pin.domain and p.source != pin.source
        for p, _ in trust.pins.values()
    )


def document(e, login, trust):
    b = e.intent.business
    m = b.mandate
    if not m:
        return "missing"
    if not m.signature or m.issuer not in trust.pins:
        return "untrusted"
    pin, key = trust.pins[m.issuer]
    if pin.source != "Mandates" or (pin.service, m.service, m.principal, m.order) != (
        e.service,
        e.service,
        e.principal,
        b.order,
    ):
        return "wrong scope"
    if not independent(trust, m):
        return "shared trust domain"
    try:
        key.verify(base64.b64decode(m.signature, validate=True), mandate_bytes(m))
    except (InvalidSignature, ValueError):
        return "invalid signature"
    if not m.observed <= m.issued < login.at < e.at < m.expires:
        return "outside pre-login window"
    if m.terms.verb != "pay" or not intent.correct_unit(m.terms):
        return "invalid terms"
    return "verified"


def current(e, claim, login, trust):
    state = intent.verify(e, claim, trust, login)
    if state != "verified":
        return state
    if not independent(trust, claim):
        return "shared trust domain"
    if claim.observed < e.intent.consent.issued or e.at - claim.observed > timedelta(seconds=60):
        return "stale"
    return "verified"


def inspect(e, row, login, trust, reused):
    b = e.intent.business
    check = {"mandate": "missing", "owner": "missing", "conflicts": []}
    if row["decision"] != "supported" or not login or not b or e.operation != "pay":
        return check
    m = b.mandate
    check.update(order=b.order, supplier=b.supplier)
    state = document(e, login, trust)
    if state == "verified":
        state = current(e, b.status, login, trust)
        check.update(
            revision=m.revision,
            expected=m.terms.model_dump(),
            expected_supplier=m.supplier,
            issued=m.issued.isoformat(),
        )
        if state == "verified":
            if b.status.issuer != m.issuer or b.status.digest != mandate_digest(m):
                state = "unlinked status"
            else:
                state = b.status.state
                if state in ("withdrawn", "consumed"):
                    check["conflicts"].append("mandate " + state)
                if state == "current":
                    delta = intent.differences(m.terms, e.intent.requested)
                    if m.supplier != b.supplier:
                        delta.append("supplier")
                    check["delta"] = delta
                    if delta:
                        check["conflicts"].append("mandate differs on " + ", ".join(delta))
        if reused:
            check["conflicts"].append("mandate reused")
    check["mandate"] = state
    owner = b.ownership
    status = current(e, owner, login, trust)
    if status == "verified":
        if owner.account != e.intent.requested.recipient:
            status = "wrong account"
        else:
            status = owner.outcome
            if status == "match":
                if not owner.holder:
                    status = "unresolved"
                elif owner.holder != b.supplier:
                    status = "different holder"
            if status in ("different holder", "no_match", "closed"):
                check["conflicts"].append("recipient " + status)
            if owner.holder:
                check["holder"] = owner.holder
    check["owner"] = status
    return check


def decide(base, check, mode="combined"):
    if mode not in ("legacy", "mandate", "owner", "combined"):
        raise ValueError("Unknown business screen")
    if mode == "legacy" or base["decision"] != "supported":
        return {"decision": base["decision"], "reason": base["reason"], "possible_misled": False}
    issues = [
        s
        for s in check["conflicts"]
        if mode == "combined" or s.startswith("mandate" if mode == "mandate" else "recipient")
    ]
    if issues:
        return {"decision": "review", "reason": issues[0], "possible_misled": True}
    for k, expected in (("mandate", "current"), ("owner", "match")):
        if mode in (k, "combined") and check[k] != expected:
            return {"decision": "undecided", "reason": k + " " + check[k], "possible_misled": False}
    return {"decision": "supported", "reason": "evidence aligned", "possible_misled": False}


def evaluate_rows(records, trust):
    by_id = {e.id: e for e in records}
    seen = set()
    for _, batch in groupby(intent.audit(records, trust), key=lambda x: x[0].at):
        pending = []
        reservations = Counter()
        for e, row, receipt in batch:
            b = e.intent.business
            key = None
            if b and e.kind == "allow" and e.operation == "pay" and trust.verify(e) == "verified":
                key = (e.service, b.order)
                reservations[key] += 1
            pending.append((e, row, receipt, key))
        for e, row, receipt, key in pending:
            if e.intent.requested.verb == "pay":
                login = by_id.get(row.get("login"))
                check = inspect(e, row, login, trust, key in seen or reservations[key] > 1)
                row["business"] = {**check, **decide(row, check)}
            yield e, row, receipt
        seen.update(reservations)
