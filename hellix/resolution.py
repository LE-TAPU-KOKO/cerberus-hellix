"""Separate reserve witnesses for retrospective control-conflict decisions."""

import base64
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated, Literal

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import AwareDatetime, Field, StrictBool

from . import calibration, coordination
from . import transparency as log
from .adjudication import Anchor, Reviewer
from .schema import ControlEdge, Fingerprint, Identity, IntentData

Score = Annotated[int, Field(strict=True, ge=50, le=100)]


class Outcome(IntentData):
    authorization: Identity
    scope: Fingerprint
    resolved: AwareDatetime
    agreed: StrictBool | None
    score: Score
    conflict: StrictBool


class Book(IntentData):
    service: Identity
    roster: Fingerprint
    issued: AwareDatetime
    revision: Identity
    witnesses: tuple[Reviewer, Reviewer]
    records: tuple[Outcome, ...] = Field(max_length=4096)
    checks: tuple[Outcome, ...] = Field(default=(), max_length=4096)
    seals: tuple[str, ...] = Field(default=(), max_length=2)


class Report(IntentData):
    service: Identity
    authorization: Identity
    scope: Fingerprint
    head: Fingerprint
    slot: Literal["Ownership", "Assurance"]
    observed: AwareDatetime
    score: Score
    complete: StrictBool
    links: tuple[ControlEdge, ...] = Field(max_length=64)
    signature: str = Field(default="", max_length=128)


SLOTS = ("Ownership", "Assurance")


def head(book):
    return log.digest(
        ["hellix/reserve/history/v1", book.model_dump(mode="json", exclude={"seals"})]
    )


def message(report):
    return bytes.fromhex(
        log.digest(
            ["hellix/reserve/report/v1", report.model_dump(mode="json", exclude={"signature"})]
        )
    )


def sign_book(book, signers):
    if book.seals or len(signers) != 2:
        raise ValueError("Expected two auditors and a new history")
    data = bytes.fromhex(head(book))
    return book.model_copy(
        update={"seals": tuple(base64.b64encode(s(data)).decode() for s in signers)}
    )


def sign(report, signer):
    if report.signature:
        raise ValueError("Expected an unsigned report")
    return report.model_copy(
        update={"signature": base64.b64encode(signer(message(report))).decode()}
    )


@dataclass(frozen=True)
class Panel:
    pin: Anchor
    book: Book
    keys: tuple
    profile: dict
    monitor: calibration.Monitor
    ids: frozenset
    scopes: frozenset


def validate(book, pin, prior, trust):
    if (
        book.service != pin.service
        or prior.service != pin.service
        or book.roster != log.roster(trust, pin.service)
        or len(book.seals) != 2
        or head(book) != pin.head
    ):
        raise ValueError("Wrong reserve profile")
    keys = separate_keys(prior, pin, book.witnesses, trust)
    verify_seals(keys, book.seals, pin.head)
    return calibrated_panel(book, pin, keys)


def separate_keys(prior, pin, witnesses, trust):
    used = {k.public_bytes_raw() for _, k in trust.pins.values()}
    domains = {d for p, _ in trust.pins.values() for d in (p.domain, *p.roots)}
    keys = []
    for reviewer in (*prior.reviewers, *pin.reviewers, *witnesses):
        raw = base64.b64decode(reviewer.public_key, validate=True)
        roots = {reviewer.domain, *reviewer.roots}
        if raw in used or roots & domains:
            raise ValueError("Reserve authority overlaps another source")
        keys.append(Ed25519PublicKey.from_public_bytes(raw))
        used.add(raw)
        domains.update(roots)
    return tuple(keys)


def verify_seals(keys, seals, digest):
    for key, seal in zip(keys[2:4], seals, strict=True):
        key.verify(base64.b64decode(seal, validate=True), bytes.fromhex(digest))


def calibrated_panel(book, pin, keys):
    ids = set()
    scopes = set()
    last = book.issued - timedelta(days=90)
    if book.records and book.checks and book.checks[0].resolved <= book.records[-1].resolved:
        raise ValueError("Overlapping calibration and monitoring windows")
    for r in (*book.records, *book.checks):
        if r.authorization in ids or r.scope in scopes or not last <= r.resolved <= book.issued:
            raise ValueError("Repeated, expired or noncausal calibration record")
        ids.add(r.authorization)
        scopes.add(r.scope)
        last = r.resolved
    profile = calibration.calibrate((r.agreed, r.score, r.conflict) for r in book.records)
    monitor = calibration.Monitor(profile)
    for r in book.checks:
        monitor.update(r.agreed, r.score, r.conflict)
    return Panel(pin, book, tuple(keys[-2:]), profile, monitor, frozenset(ids), frozenset(scopes))


def read(panel, event, slot, report):
    return read_report(panel.keys, panel.pin.head, event, slot, report)


def read_report(keys, expected_head, event, slot, report):
    if (
        report.slot != SLOTS[slot]
        or report.head != expected_head
        or event.id != report.authorization
        or event.service != report.service
        or log.scope(event) != report.scope
        or not timedelta(0) <= report.observed - event.at <= timedelta(hours=24)
    ):
        raise ValueError("Wrong reserve report binding")
    keys[slot].verify(base64.b64decode(report.signature, validate=True), message(report))
    graph = coordination.control_graph(report)
    if graph["state"] != "complete" or graph["dependencies"]:
        raise ValueError("Incomplete or dependent control graph")
    return bool(graph["conflicts"]), frozenset(report.links)


def resolve(
    panel, event, fetch, allow_clear, expected, budget, result, errors, *, review_only=False
):
    """No primary vote or current case label enters this path."""
    if panel is None:
        return "undecided", "reserve calibration unverified"
    if (
        event.service != panel.pin.service
        or event.id in panel.ids
        or log.scope(event) in panel.scopes
        or not timedelta(0) < event.at - panel.book.issued <= timedelta(days=30)
    ):
        return "undecided", "expired or overlapping calibration"
    detail = result["resolution"] = {
        "service": panel.pin.service,
        "revision": panel.book.revision,
        "head": panel.pin.head,
        "issued": panel.book.issued.isoformat(),
        "monitor": panel.monitor.state,
        **panel.profile,
    }
    if budget < 2:
        return "undecided", "two reserve reads required"
    if review_only and not panel.monitor.review_enabled():
        return "undecided", "reserve review unavailable"
    if not any(v["chosen"] for v in panel.profile["rules"].values()):
        return "undecided", "insufficient domain calibration"
    if not panel.monitor.enabled():
        return "undecided", "reserve error alarm"
    answers = []
    for i, name in enumerate(SLOTS):
        step = {"source": name, "outcome": "unavailable"}
        result["steps"].append(step)
        try:
            report = fetch(name)
            conflict, links = read(panel, event, i, report)
        except errors:
            return "undecided", "reserve report unavailable or invalid"
        step.update(
            outcome="conflict" if conflict else "clear",
            score=report.score,
            reference=message(report).hex(),
        )
        answers.append((conflict, links, report.score))
    if answers[0][:2] != answers[1][:2]:
        return "undecided", "reserve control maps disagree"
    result["votes"] = 2
    conflict, links, _ = answers[0]
    detail["score"] = min(x[2] for x in answers)
    detail["direction"] = "review" if conflict else "supported"
    decision, reason = panel.monitor.assess(conflict, detail["score"])
    if review_only and decision == "supported":
        return "undecided", "review-only recheck cannot add support"
    if decision == "supported" and (not allow_clear or any(links != g for g in expected)):
        return "undecided", "earlier payment evidence still disputed"
    return decision, reason
