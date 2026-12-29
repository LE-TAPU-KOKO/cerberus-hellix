"""Dual-attested finite audit. Only a member of the signed, held-out cohort may be reviewed."""

import base64
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

from pydantic import AwareDatetime, Field, StrictBool, StrictInt

from . import resolution as res
from . import transparency as log
from .limited import MIN_SCORE, Frame
from .schema import Fingerprint, Identity, IntentData


class Window(IntentData):
    service: Identity
    roster: Fingerprint
    revision: Identity
    witnesses: tuple[res.Reviewer, res.Reviewer]
    opened: AwareDatetime
    locked: AwareDatetime
    budget: StrictInt


class Entry(IntentData):
    authorization: Identity
    scope: Fingerprint
    at: AwareDatetime
    reports: tuple[Fingerprint, Fingerprint]
    scores: tuple[StrictInt, StrictInt]
    matching: StrictBool


class Cohort(IntentData):
    window: Window
    entries: tuple[Entry, ...] = Field(min_length=1, max_length=4096)


class Label(IntentData):
    index: Annotated[int, Field(strict=True, ge=0, lt=4096)]
    conflict: StrictBool


class Batch(IntentData):
    cohort: Cohort
    seed: Fingerprint
    drawn: AwareDatetime
    issued: AwareDatetime
    labels: tuple[Label, ...] = Field(max_length=64)
    seals: tuple[str, ...] = Field(default=(), max_length=2)


class Pin(res.Anchor):
    commitment: Fingerprint
    seed: Fingerprint
    drawn: AwareDatetime


def digest(kind, data):
    return log.digest(["hellix/finite/" + kind + "/v1", data.model_dump(mode="json")])


def head(book):
    return digest("assessment", book.model_copy(update={"seals": ()}))


def sign(book, signers):
    if book.seals or len(signers) != 2:
        raise ValueError("Two assessors must seal a fresh batch")
    data = bytes.fromhex(head(book))
    return book.model_copy(
        update={"seals": tuple(base64.b64encode(s(data)).decode() for s in signers)}
    )


def frame(cohort):
    return Frame.freeze((r.scores for r in cohort.entries), (r.matching for r in cohort.entries))


def assignments(cohort, seed):
    return frame(cohort).draw(cohort.window.budget, seed)


def inspect_pair(keys, window, event, reports):
    if (
        event.service != window.service
        or not window.opened <= event.at < window.locked
        or len(reports) != 2
        or any(r.observed > window.locked for r in reports)
    ):
        raise ValueError("Outside locked window")
    signed = []
    graphs = []
    for slot, r in enumerate(reports):
        conflict, links = res.read_report(keys, digest("window", window), event, slot, r)
        signed.append(r.score if conflict else -r.score)
        graphs.append(links)
    return Entry(
        authorization=event.id,
        scope=log.scope(event),
        at=event.at,
        reports=tuple(res.message(r).hex() for r in reports),
        scores=tuple(signed),
        matching=graphs[0] == graphs[1],
    )


@dataclass(frozen=True)
class Verified:
    book: Batch
    pin: Pin
    keys: tuple
    result: dict
    lookup: dict
    held: frozenset


def validate(book, pin, prior, trust):
    c = book.cohort
    w = c.window
    if (
        w.service != pin.service
        or w.service != prior.service
        or w.roster != log.roster(trust, w.service)
        or digest("cohort", c) != pin.commitment
        or book.seed != pin.seed
        or book.drawn != pin.drawn
        or head(book) != pin.head
        or not w.opened < w.locked < book.drawn < book.issued
        or book.issued - w.opened > timedelta(days=31)
    ):
        raise ValueError("Unbound batch or invalid chronology")
    keys = res.separate_keys(prior, pin, w.witnesses, trust)
    res.verify_seals(keys, book.seals, pin.head)
    lookup = {r.authorization: i for i, r in enumerate(c.entries)}
    if (
        len(lookup) != len(c.entries)
        or len({r.scope for r in c.entries}) != len(c.entries)
        or any(not w.opened <= r.at < w.locked for r in c.entries)
        or len({h for r in c.entries for h in r.reports}) != 2 * len(c.entries)
    ):
        raise ValueError("Invalid batch member or reused report")
    labels = {r.index: r.conflict for r in book.labels}
    if len(labels) != len(book.labels):
        raise ValueError("Repeated adjudication")
    result = frame(c).assess(w.budget, book.seed, labels)
    return Verified(book, pin, keys[-2:], result, lookup, frozenset(labels))


def resolve(panel, event, fetch, budget, result, errors):
    if panel is None:
        return "undecided", "finite audit unverified"
    i = panel.lookup.get(event.id)
    c = panel.book.cohort
    if (
        i is None
        or event.service != c.window.service
        or c.entries[i].scope != log.scope(event)
        or c.entries[i].at != event.at
    ):
        return "undecided", "outside audited batch"
    result["batch"] = {
        **panel.result,
        "commitment": panel.pin.commitment,
        "revision": c.window.revision,
        "issued": panel.book.issued.isoformat(),
        "index": i,
    }
    if i in panel.held:
        return "undecided", "audit sample excluded"
    entry = c.entries[i]
    if not entry.matching or min(entry.scores) < MIN_SCORE:
        return "undecided", "outside review cohort"
    if panel.result["flags"]:
        return "undecided", "possible shared failure"
    if not panel.result["release"]:
        return "undecided", "insufficient finite audit"
    if budget < 2:
        return "undecided", "two batch reads required"
    reports = []
    try:
        for name in res.SLOTS:
            result["steps"].append({"source": name, "outcome": "unavailable"})
            reports.append(fetch(name))
        if inspect_pair(panel.keys, c.window, event, reports) != entry:
            raise ValueError("Changed reports")
    except errors:
        return "undecided", "batch report unavailable or invalid"
    for step, r, h in zip(result["steps"], reports, entry.reports, strict=True):
        step.update(outcome="conflict", score=r.score, reference=h)
    result["votes"] = 2
    return "review", "audited batch conflict"
