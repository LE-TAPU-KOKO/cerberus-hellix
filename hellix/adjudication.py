"""Locally pinned, dual-attested past outcomes. No data from the uploaded trace can set trust."""

import base64
from datetime import timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import AwareDatetime, Field, StrictBool

from . import transparency
from .adaptive import History
from .schema import Fingerprint, Identity, IntentData


class Audit(IntentData):
    authorization: Identity
    scope: Fingerprint
    observed: AwareDatetime
    resolved: AwareDatetime
    reports: tuple[StrictBool, StrictBool, StrictBool]
    conflict: StrictBool


class Ledger(IntentData):
    service: Identity
    roster: Fingerprint
    issued: AwareDatetime
    records: tuple[Audit, ...] = Field(max_length=4096)
    seals: tuple[str, ...] = Field(default=(), max_length=2)


class Reviewer(IntentData):
    domain: Identity
    roots: tuple[Identity, ...] = Field(default=(), max_length=12)
    public_key: str = Field(max_length=64)


class Anchor(IntentData):
    service: Identity
    head: Fingerprint
    reviewers: tuple[Reviewer, Reviewer]


def commitment(book):
    return transparency.digest(
        ["hellix/outcomes/v1", book.model_dump(mode="json", exclude={"seals"})]
    )


def sign(book, signers):
    if book.seals or len(signers) != 2:
        raise ValueError("Expected two adjudicators and an unsigned book")
    message = bytes.fromhex(commitment(book))
    return book.model_copy(
        update={"seals": tuple(base64.b64encode(s(message)).decode() for s in signers)}
    )


def verify(book, pin, trust, event, roles):
    if (
        event.service != pin.service
        or book.service != pin.service
        or len(book.seals) != 2
        or commitment(book) != pin.head
        or book.roster != transparency.roster(trust, pin.service)
        or not timedelta(0) < event.at - book.issued <= timedelta(days=30)
    ):
        raise ValueError("Wrong, unavailable or stale audit checkpoint")
    domains = {root for p, _ in trust.pins.values() for root in (p.domain, *p.roots)}
    keys = {k.public_bytes_raw() for _, k in trust.pins.values()}
    for reviewer, seal in zip(pin.reviewers, book.seals, strict=True):
        roots = {reviewer.domain, *reviewer.roots}
        raw = base64.b64decode(reviewer.public_key, validate=True)
        if raw in keys or roots & domains:
            raise ValueError("Shared audit origin")
        Ed25519PublicKey.from_public_bytes(raw).verify(
            base64.b64decode(seal, validate=True), bytes.fromhex(pin.head)
        )
        keys.add(raw)
        domains.update(roots)
    history = History()
    ids = {event.id}
    scopes = {transparency.scope(event)}
    last = None
    for record in book.records:
        if (
            record.authorization in ids
            or record.scope in scopes
            or not record.observed <= record.resolved <= book.issued
            or (last is not None and record.resolved < last)
        ):
            raise ValueError("Duplicate or noncausal audit")
        ids.add(record.authorization)
        scopes.add(record.scope)
        last = record.resolved
        if event.at - record.resolved <= timedelta(days=90):
            history.update(roles, record.reports, record.conflict)
    return history
