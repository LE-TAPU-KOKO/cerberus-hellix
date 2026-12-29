"""Reconcile pinned independent inventories, then read only requested evidence locally."""

import base64
import json
from collections import Counter
from dataclasses import asdict
from datetime import timedelta
from hashlib import sha256

from cryptography.exceptions import InvalidSignature
from pydantic import AwareDatetime, Field

from . import adaptive as policy
from . import adjudication, batch, coordination, lineage, resolution
from . import transparency as log
from .ingest import unique
from .schema import ControlEdge, Event, Fingerprint, Identity, IntentData
from .trust import ROOT

ROLES = ("DispatchIndex", "SettlementIndex", "ControlIndex")
ERRORS = (ValueError, TypeError, OSError, RecursionError, OverflowError, InvalidSignature)


class Pointer(IntentData):
    authorization: Identity
    at: AwareDatetime
    scope: Fingerprint
    reference: Fingerprint | None = None
    backup: bool = Field(default=False, strict=True)


class Inventory(IntentData):
    service: Identity
    issuer: Identity
    opened: AwareDatetime
    closed: AwareDatetime
    issued: AwareDatetime
    roster: Fingerprint
    entries: tuple[Pointer, ...] = Field(max_length=10000)
    signature: str = Field(default="", max_length=128)


class Observation(IntentData):
    service: Identity
    issuer: Identity
    authorization: Identity
    scope: Fingerprint
    observed: AwareDatetime
    complete: bool = Field(strict=True)
    links: tuple[ControlEdge, ...] = Field(max_length=64)
    original: Event | None = None


def commit(value):
    return log.digest(["hellix/recovery/v1", value.model_dump(mode="json")])


def message(data):
    return b"hellix/inventory/v1\n" + commit(data.model_copy(update={"signature": ""})).encode()


def seal(data, signer):
    if data.signature:
        raise ValueError("Expected an unsigned inventory")
    return data.model_copy(update={"signature": base64.b64encode(signer(message(data))).decode()})


def folder(service):
    return ROOT / ".hellix/recovery" / sha256(service.encode()).hexdigest()


def load(path, model, limit):
    if path.stat().st_size > limit:
        raise ValueError("File exceeds recovery limits")
    return model.model_validate(json.loads(path.read_bytes(), object_pairs_hook=unique))


def authorities(trust, service):
    pins = {k: p for k, (p, _) in trust.pins.items() if p.service == service}
    selected = {}
    for k, p in pins.items():
        if p.source not in ROLES:
            continue
        roots = {p.domain, *p.roots}
        if p.source in selected or any(
            roots.intersection((q.domain, *q.roots)) for j, q in pins.items() if j != k
        ):
            raise ValueError("Shared or ambiguous inventory authority")
        selected[p.source] = k
    if set(selected) != set(ROLES):
        raise ValueError("Expected three inventory authorities")
    return selected


def authenticate(data, service, issuer, trust):
    pin, key = trust.pins[issuer]
    if (
        pin.service != service
        or pin.source not in ROLES
        or data.service != service
        or data.issuer != issuer
        or data.roster != log.roster(trust, service)
        or commit(data) != pin.log_head
    ):
        raise ValueError("Inventory not pinned to this service window")
    key.verify(base64.b64decode(data.signature, validate=True), message(data))
    if not timedelta(0) < data.closed - data.opened <= timedelta(days=31) or not timedelta(
        0
    ) <= data.issued - data.closed <= timedelta(days=1):
        raise ValueError("Invalid window")
    items = {}
    for item in data.entries:
        if (
            not data.opened <= item.at < data.closed
            or item.authorization in items
            or (item.backup and not item.reference)
        ):
            raise ValueError("Invalid inventory member")
        items[item.authorization] = item
    return items


def catalogs(service, trust, base):
    sources = authorities(trust, service)
    books = {}
    for role, issuer in sources.items():
        try:
            data = load(base / (role + ".json"), Inventory, 8_000_000)
            books[role] = (data, authenticate(data, service, issuer, trust))
        except ERRORS:
            continue
    if len({(d.opened, d.closed) for d, _ in books.values()}) > 1:
        raise ValueError("Incompatible inventory windows")
    return books


def discover(service, books, events, index):
    """Index membership alone discovers candidates. No proof or decision labels are opened."""
    ids = set(events) | set(index)
    for _, items in books.values():
        ids.update(items)
    results = []
    for key in sorted(ids):
        votes = {k: items[key] for k, (_, items) in books.items() if key in items}
        e = events.get(key)
        checkpoint = index.get(key)
        scopes = {p.scope for p in votes.values()}
        times = {p.at for p in votes.values()}
        if e:
            scopes.add(log.scope(e))
            times.add(e.at)
        if checkpoint:
            scopes.add(checkpoint.entry.scope)
        if len(scopes) != 1 or len(times) > 1:
            state = "binding conflict"
        elif not all(role in votes for role in ROLES[:2]):
            state = "unconfirmed"
        elif not e and not checkpoint:
            state = "outside both records"
        elif not e:
            state = "missing delivery"
        elif not checkpoint:
            state = "not archived"
        else:
            state = "accounted"
        results.append(
            {
                "id": key,
                "service": service,
                "case": e.transaction if e else None,
                "scope": next(iter(scopes)) if len(scopes) == 1 else None,
                "state": state,
                "sources": sorted(votes),
                "delivered": bool(e),
                "logged": bool(checkpoint),
            }
        )
    return results


def read_evidence(data, item, fetch, trust):
    proof = fetch(item.reference)
    if (
        commit(proof) != item.reference
        or proof.service != data.service
        or proof.issuer != data.issuer
        or proof.authorization != item.authorization
        or proof.scope != item.scope
        or not item.at <= proof.observed <= data.issued
        or proof.observed - item.at > timedelta(days=1)
        or bool(proof.original) != item.backup
    ):
        raise ValueError("Mismatched observation")
    original = proof.original
    if original and (
        original.service != data.service
        or original.id != item.authorization
        or original.at != item.at
        or not original.intent
        or original.operation != "pay"
        or not original.intent.business
        or not original.intent.business.evidence
        or log.scope(original) != proof.scope
        or trust.verify(original) != "verified"
    ):
        raise ValueError("Invalid original")
    graph = coordination.control_graph(proof)
    vote = None
    if graph["state"] == "complete":
        if graph["conflicts"]:
            vote = (
                "conflict",
                tuple(sorted((tuple(x["pair"]), x["root"]) for x in graph["conflicts"])),
            )
        elif not graph["dependencies"]:
            vote = ("clear", frozenset(proof.links))
    return vote, original


def verify(
    item,
    books,
    fetch,
    trust,
    event,
    row,
    login,
    checkpoint,
    budget=3,
    adaptive=True,
    unanimous=False,
    artifacts=None,
    strategy="legacy",
    history=None,
    reserve=None,
    reserve_fetch=None,
):
    """One read per committed observation. Never modify the trace or authorization."""
    if type(budget) is not int or not 0 <= budget <= 3:
        raise ValueError("Expected zero to three reads")
    threshold = 3 if unanimous else 2
    prior = row.get("transparency", {}) if row else {}
    result = {
        "id": item["id"],
        "budget": budget,
        "threshold": threshold,
        "prior": prior.get("decision", "unavailable"),
        "steps": [],
        "archive_recovered": [],
        "original": None,
        "votes": 0,
    }

    def done(reason, decision="undecided"):
        return {**result, "reason": reason, "decision": decision, "reads": len(result["steps"])}

    if item["state"] == "binding conflict":
        return done(item["state"])
    if event and (not row or row.get("legitimacy", {}).get("decision") != "supported"):
        return done("earlier purchase checks unresolved")
    # This archive was already authenticated in 0.15. Only report exact verified copies.
    complete = False
    adverse = False
    if (
        event
        and login
        and checkpoint
        and prior.get("sequence")
        and prior.get("log", {}).get("state") == "verified"
    ):
        saved = checkpoint.entry.reports
        panel = lineage.inspect(log.with_reports(event, saved), login, trust)
        verified = {p["issuer"] for p in panel["reports"] if p["status"] == "verified"}
        result["archive_recovered"] = sorted(set(prior.get("lost", ())) & verified)
        if artifacts is not None:
            artifacts["reports"] = [
                c.model_dump(mode="json", exclude_none=True)
                for c in saved
                if c.issuer in result["archive_recovered"]
            ]
        complete = (
            panel["matches"] == 5
            and panel["clean"] == 5
            and prior["loss"] in ("complete", "delivery gap")
            and row["coordination"]["decision"] == "supported"
            and not row["lineage"]["cycles"]
            and not row["lineage"]["truncated"]
            and prior["log"].get("complete_window", False)
            and row["receipt"]["state"] == "matched"
        )
        adverse = bool(panel["conflicts"] or any(panel["adverse"].values()))
    if item["state"] == "unconfirmed":
        return done(item["state"])

    def consult_reserve(review_only=False):
        if unanimous:
            return done("three-source rule incompatible with two reserve witnesses")
        if (
            trust.verify(event) != "verified"
            or event.service != item["service"]
            or item["id"] != event.id
        ):
            return done("unverified action binding")
        if strategy == "batch":
            decision, reason = batch.resolve(reserve, event, reserve_fetch, budget, result, ERRORS)
            return done(reason, decision)
        expected = []
        if not review_only and complete and not adverse:
            expected = [
                frozenset(event.intent.business.evidence.organization.links),
                *(frozenset(c.links) for c in saved),
            ]
        decision, reason = resolution.resolve(
            reserve,
            event,
            reserve_fetch,
            complete and not adverse,
            expected,
            budget - len(result["steps"]),
            result,
            ERRORS,
            review_only=review_only,
        )
        return done(reason, decision)

    if strategy in ("reserve", "batch") and event:
        return consult_reserve()
    plans = []
    for role in ROLES:
        if role in books:
            data, entries = books[role]
            p = entries.get(item["id"])
            if p and p.reference:
                plans.append((role, data, p))
    if not event:
        plans = [plan for plan in plans if plan[2].backup]
    votes = Counter()
    originals = {}

    def observe(plan):
        role, data, p = plan
        step = {"source": role, "reference": p.reference, "outcome": "unavailable"}
        result["steps"].append(step)
        try:
            vote, original = read_evidence(data, p, fetch, trust)
        except ERRORS:
            pass
        else:
            if original:
                originals[commit(original)] = original
                result["original"] = original.transaction
                step["digest"] = commit(original)
                step["original"] = True
            step["outcome"] = vote[0] if vote else "insufficient"
            if vote:
                votes[vote] += 1
                if vote[0] == "conflict":
                    step["controllers"] = sorted({root for _, root in vote[1]})
            result["votes"] = max(votes.values(), default=0)
        return {"conflict": 1, "clear": 0}.get(step["outcome"], policy.FAILED)

    def legacy():
        for i, plan in enumerate(plans):
            if len(result["steps"]) >= budget:
                break
            observe(plan)
            if adaptive:
                remaining = min(len(plans) - i - 1, budget - i - 1)
                adverse_votes = max(
                    (n for (kind, _), n in votes.items() if kind == "conflict"), default=0
                )
                if event and (
                    adverse_votes >= threshold
                    or (
                        adverse_votes + remaining < threshold
                        and not (complete and result["votes"] + remaining >= 3)
                    )
                ):
                    break

    assessment = None
    if strategy != "legacy" and event:
        if history is None:
            return done("independent audit ledger unverified")
        sources = tuple(history.source(k) for k in ROLES)
        result["sources"] = {k: asdict(s) for k, s in zip(ROLES, sources, strict=True)}
        if len(plans) != 3:
            return done("incomplete independent panel")
        assessment = policy.run(
            sources,
            lambda i: observe(plans[i]),
            "balanced" if strategy in ("joint", "recheck") else strategy,
            budget,
            complete and not adverse,
            threshold,
            policy.patterns(history, ROLES) if strategy == "joint" else None,
        )
        result["assessment"] = assessment
    else:
        legacy()
    if len(originals) > 1 or (event and originals and commit(event) not in originals):
        result["original"] = None
        return done("conflicting signed copies")
    if not event:
        if originals and artifacts is not None:
            artifacts["authorization"] = next(iter(originals.values())).model_dump(
                mode="json", exclude_none=True
            )
        return done("signed original recovered" if originals else "original still missing")
    if assessment and assessment["decision"] == "undecided":
        if strategy == "recheck" and not unanimous and budget - len(result["steps"]) >= 2:
            return consult_reserve(review_only=True)
        return done(assessment["reason"])
    if result["votes"] < threshold:
        return done("insufficient independent evidence")
    winner = votes.most_common(1)[0][0]
    if winner[0] == "conflict":
        return done("independent control conflict", "review")
    if complete and not adverse and len(votes) == 1 and result["votes"] == 3:
        if winner[1] != frozenset(event.intent.business.evidence.organization.links) or any(
            winner[1] != frozenset(c.links) for c in saved
        ):
            return done("control maps disagree")
        return done("verified clear evidence", "supported")
    return done("three clear reports required" if complete else "earlier evidence still disputed")


def investigate(
    records,
    cases,
    trust,
    logs,
    base=None,
    target=None,
    budget=0,
    unanimous=False,
    artifacts=None,
    strategy="legacy",
):
    findings = []
    rows = {r["id"]: r for c in cases for r in c.get("intent", []) if "lineage" in r}
    lookup = {e.id: e for e in records}
    services = {pin.service for pin, _ in trust.pins.values() if pin.source in ROLES}
    for service in sorted(services & logs.keys()):
        path = base or folder(service)
        try:
            books = catalogs(service, trust, path)
        except ERRORS:
            books = {}
        events = {
            e.id: e
            for e in records
            if e.operation == "pay"
            and e.intent
            and e.service == service
            and trust.verify(e) == "verified"
        }
        index = logs[service][1]
        items = discover(service, books, events, index)
        report = {
            "service": service,
            "verified_sources": len(books),
            "items": items,
            "anchors": {k: commit(m) for k, (m, _) in books.items()},
            "log_head": logs[service][0].get("head"),
        }
        findings.append(report)
        for item in items:
            if target != (service, item["id"]):
                continue
            row = rows.get(item["id"]) if item["delivered"] else None
            history = None
            reserve = None
            action = events.get(item["id"])
            if strategy != "legacy" and item["delivered"]:
                try:
                    anchor_path = (
                        base / "reviewers.json"
                        if base
                        else ROOT / ".hellix/reviewers" / (path.name + ".json")
                    )
                    anchor = load(anchor_path, adjudication.Anchor, 16000)
                    if strategy == "batch":
                        pin_path = (
                            base / "batch-pin.json"
                            if base
                            else ROOT / ".hellix/batch" / (path.name + ".json")
                        )
                        pin = load(pin_path, batch.Pin, 16000)
                        book = load(path / "batch.json", batch.Batch, 4000000)
                        reserve = batch.validate(book, pin, anchor, trust)
                        report["audit_head"] = pin.head
                    elif strategy != "reserve":
                        ledger = load(path / "audits.json", adjudication.Ledger, 4000000)
                        history = adjudication.verify(ledger, anchor, trust, action, ROLES)
                        report["audit_head"] = anchor.head
                    if strategy in ("reserve", "recheck"):
                        pin_path = (
                            base / "reserve-pin.json"
                            if base
                            else ROOT / ".hellix/reserve" / (path.name + ".json")
                        )
                        pin = load(pin_path, adjudication.Anchor, 16000)
                        book = load(path / "reserve.json", resolution.Book, 4000000)
                        reserve = resolution.validate(book, pin, anchor, trust)
                        if strategy == "reserve":
                            report["audit_head"] = pin.head
                except ERRORS:
                    pass
            report["check"] = verify(
                item,
                books,
                lambda ref, path=path: load(path / (ref + ".json"), Observation, 400000),
                trust,
                events.get(item["id"]),
                row,
                lookup.get(row.get("login")) if row else None,
                index.get(item["id"]),
                budget,
                unanimous=unanimous,
                artifacts=artifacts,
                strategy=strategy,
                history=history,
                reserve=reserve,
                reserve_fetch=lambda name, path=path, action=action: load(
                    path
                    / (
                        log.scope(action)
                        + ("-batch-" if strategy == "batch" else "-")
                        + name
                        + ".json"
                    ),
                    resolution.Report,
                    400000,
                ),
            )
            report["check"].update(strategy=strategy, audit_head=report.get("audit_head"))
    return findings
