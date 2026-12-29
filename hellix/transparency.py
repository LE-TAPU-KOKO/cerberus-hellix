"""Local append-only evidence log with separately retained heads and stateful witnesses."""

import base64
import json
import os
from datetime import timedelta
from hashlib import sha256

from cryptography.exceptions import InvalidSignature
from pydantic import AwareDatetime, Field

from . import lineage
from .ingest import unique
from .schema import Fingerprint, Identity, IntentData, Lineage
from .trust import ROOT

GENESIS = "0" * 64
OPERATOR = "EvidenceLog"
WITNESS = "LogWitness"


class Entry(IntentData):
    service: Identity
    authorization: Identity
    scope: Fingerprint
    roster: Fingerprint
    recorded: AwareDatetime
    sequence: int = Field(strict=True, ge=1, le=10000)
    previous: Fingerprint
    reports: tuple[Lineage, ...] = Field(max_length=5)


class Seal(IntentData):
    issuer: Identity
    signature: str = Field(max_length=128)


class Checkpoint(IntentData):
    entry: Entry
    operator: Seal
    witnesses: tuple[Seal, ...] = Field(max_length=4)


def digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def head(entry):
    return digest(["hellix/log/v1", entry.model_dump(mode="json")])


def scope(event):
    data = event.model_dump(mode="json", exclude_none=True, exclude={"signature"})
    data.get("intent", {}).get("business", {}).get("evidence", {}).pop("lineage", None)
    return digest(["hellix/payment/v1", data])


def roster(trust, service):
    config = {
        i: p.model_dump(exclude={"log_head", "lineage_suspended"})
        for i, (p, _) in trust.pins.items()
        if p.service == service
    }
    return digest(["hellix/roster/v1", config])


def credentials(trust, service):
    pins = {i: p for i, (p, _) in trust.pins.items() if p.service == service}
    logs = [i for i, p in pins.items() if p.source == OPERATOR]
    peers = {i for i, p in pins.items() if p.source == WITNESS}
    if len(logs) != 1 or len(peers) != 4:
        raise ValueError("invalid log roster")
    for i in [*logs, *peers]:
        roots = {pins[i].domain, *pins[i].roots}
        if any(roots.intersection((p.domain, *p.roots)) for j, p in pins.items() if j != i):
            raise ValueError("shared log authority")
    return logs[0], peers


def payload(entry, role, issuer):
    return f"hellix/checkpoint/v1\n{role}\n{issuer}\n{head(entry)}".encode()


def sign(entry, role, issuer, signer):
    return Seal(
        issuer=issuer, signature=base64.b64encode(signer(payload(entry, role, issuer))).decode()
    )


def verify(entry, seal, trust, role, allowed):
    if seal.issuer not in allowed:
        return False
    try:
        trust.pins[seal.issuer][1].verify(
            base64.b64decode(seal.signature, validate=True), payload(entry, role, seal.issuer)
        )
    except (InvalidSignature, ValueError):
        return False
    return True


def propose(event, trust, recorded, signer, previous=None):
    """Called by the log operator on the original authenticated payment."""
    operator, _ = credentials(trust, event.service)
    if (
        trust.verify(event) != "verified"
        or not event.intent
        or not event.intent.business
        or not event.intent.business.evidence
        or event.operation != "pay"
    ):
        raise ValueError("expected authenticated purchase")
    if not event.at <= recorded <= event.at + timedelta(minutes=1):
        raise ValueError("late registration")
    if previous and (event.service != previous.service or recorded < previous.recorded):
        raise ValueError("wrong predecessor")
    entry = Entry(
        service=event.service,
        authorization=event.id,
        scope=scope(event),
        recorded=recorded,
        roster=roster(trust, event.service),
        sequence=previous.sequence + 1 if previous else 1,
        previous=head(previous) if previous else GENESIS,
        reports=event.intent.business.evidence.lineage or (),
    )
    return Checkpoint(entry=entry, operator=sign(entry, OPERATOR, operator, signer), witnesses=())


def witness(candidate, trust, issuer, signer, store):
    """Each witness keeps its own durable SQLite store. Refuse alternate successors."""
    entry = candidate.entry
    op, peers = credentials(trust, entry.service)
    if (
        issuer not in peers
        or not verify(entry, candidate.operator, trust, OPERATOR, {op})
        or entry.roster != roster(trust, entry.service)
    ):
        raise ValueError("untrusted proposal")
    current = head(entry)
    if store.in_transaction or store.autocommit is True:
        raise ValueError("use a dedicated SQLite connection with default transaction control")
    with store:
        store.execute(
            "CREATE TABLE IF NOT EXISTS heads(service TEXT, issuer TEXT, seq INTEGER, digest TEXT, PRIMARY KEY(service,issuer))"
        )
        store.execute("BEGIN IMMEDIATE")
        prior = store.execute(
            "SELECT seq,digest FROM heads WHERE service=? AND issuer=?", (entry.service, issuer)
        ).fetchone() or (0, GENESIS)
        if prior not in ((entry.sequence - 1, entry.previous), (entry.sequence, current)):
            raise ValueError("witness history mismatch")
        result = sign(entry, WITNESS, issuer, signer)
        if not verify(entry, result, trust, WITNESS, {issuer}):
            raise ValueError("wrong witness key")
        store.execute(
            "INSERT OR REPLACE INTO heads VALUES(?,?,?,?)",
            (entry.service, issuer, entry.sequence, current),
        )
    return result


def check(chain, service, trust, anchor):
    """Replay from genesis. A valid prefix cannot substitute for a pinned terminal head."""
    op, peers = credentials(trust, service)
    if not anchor:
        raise ValueError("missing trusted head")
    expected = roster(trust, service)
    previous = GENESIS
    by_id = {}
    last = None
    for i, c in enumerate(chain, 1):
        e = c.entry
        if e.service != service or e.roster != expected:
            raise ValueError("log context mismatch")
        if (
            e.previous != previous
            or e.sequence != i
            or e.authorization in by_id
            or (last and e.recorded < last)
        ):
            raise ValueError("log discontinuity")
        if not verify(e, c.operator, trust, OPERATOR, {op}):
            raise ValueError("invalid operator seal")
        valid = {v.issuer for v in c.witnesses if verify(e, v, trust, WITNESS, peers)}
        if len(valid) < 3 or len(valid) != len(c.witnesses):
            raise ValueError("insufficient or invalid witnesses")
        by_id[e.authorization] = c
        previous = head(e)
        last = e.recorded
    if not by_id or previous != anchor:
        raise ValueError("terminal head mismatch")
    return by_id


def location(service):
    return ROOT / ".hellix/transparency" / (sha256(service.encode()).hexdigest() + ".jsonl")


def read(path):
    if path.stat().st_size > 128 * 1024 * 1024:
        raise ValueError("oversized log")
    with path.open(encoding="utf8") as f:
        for i, line in enumerate(f, 1):
            if i > 10000 or len(line) > 500000:
                raise ValueError("oversized log")
            yield Checkpoint.model_validate(json.loads(line, object_pairs_hook=unique))


def publish(path, checkpoint, trust):
    """Single writer. Check the witnessed extension before appending. Pin returned head independently."""
    service = checkpoint.entry.service
    path.parent.mkdir(parents=True, exist_ok=True)
    history = list(read(path)) if path.exists() else []
    current = head(checkpoint.entry)
    check([*history, checkpoint], service, trust, current)
    raw = checkpoint.model_dump_json().encode() + b"\n"
    if path.exists() and path.stat().st_size:
        with path.open("rb") as source:
            source.seek(-1, os.SEEK_END)
            if source.read(1) != b"\n":
                raw = b"\n" + raw
    if (
        len(raw) > 500000
        or (path.stat().st_size if path.exists() else 0) + len(raw) > 128 * 1024 * 1024
    ):
        raise ValueError("log capacity exceeded")
    with path.open("ab") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return current


def with_reports(event, reports):
    business = event.intent.business
    evidence = business.evidence.model_copy(update={"lineage": tuple(reports)})
    intent = event.intent.model_copy(
        update={"business": business.model_copy(update={"evidence": evidence})}
    )
    return event.model_copy(update={"intent": intent})


def assess(event, row, login, trust, checkpoint, window_ok=True):
    """Keep receipt verification, evidence loss and business decisions separate."""
    result = {"decision": "undecided", "loss": "unverified", "alert": False}

    def done(reason, decision="undecided"):
        return {**result, "decision": decision, "reason": reason}

    if row["legitimacy"]["decision"] != "supported":
        return done(row["legitimacy"]["reason"], row["legitimacy"]["decision"])
    if checkpoint is None:
        return done("authorization absent from log")
    e = checkpoint.entry
    result.update(
        sequence=e.sequence, head=head(e), witnesses=[x.issuer for x in checkpoint.witnesses]
    )
    if (
        e.authorization != event.id
        or e.service != event.service
        or scope(event) != e.scope
        or trust.verify(event) != "verified"
    ):
        return done("authorization binding mismatch")
    if not event.at <= e.recorded <= event.at + timedelta(minutes=1):
        return done("registration outside window")
    expected = {
        i
        for i, (p, _) in trust.pins.items()
        if p.service == event.service and p.source == "Lineage"
    }
    source = {c.issuer: c for c in e.reports}
    delivered = event.intent.business.evidence.lineage or ()
    now = {c.issuer: c for c in delivered}
    if (
        len(source) != len(e.reports)
        or len(now) != len(delivered)
        or len(expected) != 5
        or (source.keys() | now.keys()) - expected
    ):
        return done("unexpected or repeated issuer")
    archived = lineage.inspect(with_reports(event, e.reports), login, trust)
    lost = source.keys() - now.keys()
    changed = {k for k in source.keys() & now.keys() if source[k] != now[k]}
    absent = expected - source.keys()
    adverse = {
        x["issuer"]
        for x in archived["reports"]
        if x.get("map") == "conflict" or "adverse" in x.get("grades", {}).values()
    }
    clear = {
        x["issuer"]
        for x in archived["reports"]
        if x.get("map") == "clear" and all(v == "reliable" for v in x["grades"].values())
    }
    result.update(
        issuers=sorted(expected),
        registered=len(source),
        present=len(now),
        absent=sorted(absent),
        lost=sorted(lost),
        changed=sorted(changed),
        late=sorted(now.keys() - source.keys()),
        adverse=sorted(adverse),
        usable=archived["valid"],
    )
    if changed or now.keys() - source.keys():
        result.update(loss="substitution", alert=True)
        return done("delivered reports differ from log")
    if lost:
        selective = bool(
            adverse
            and lost == adverse
            and now
            and now.keys() <= clear
            and not absent
            and archived["valid"] == 5
        )
        result.update(loss="dissent missing" if selective else "delivery gap", alert=True)
        return done("only contrary reports disappeared" if selective else "logged reports missing")
    if absent:
        result.update(loss="registration gap", alert=True)
        return done("expected reports never logged")
    if archived["valid"] != 5:
        return done("five independent verified sources required")
    result["loss"] = "complete"
    if not window_ok:
        return done("payment window incomplete")
    if any(x["votes"] == 5 for x in archived["conflicts"]):
        return done("unanimous control conflict", "review")
    if any(archived["adverse"][x["role"]] == 5 for x in row["lineage"]["cycles"]):
        return done("unanimous adverse cycle", "review")
    if row["lineage"]["decision"] == "supported" and archived["matches"] == 5:
        return done("complete and consistent", "supported")
    return done("unresolved evidence conflict")


def audit(records, trust, service, path):
    try:
        op, _ = credentials(trust, service)
        anchor = trust.pins[op][0].log_head
        indexed = check(read(path), service, trust, anchor)
    except (ValueError, TypeError, OSError, RecursionError, OverflowError):
        return {"state": "unverified log or head"}, {}
    payments = {
        e.id: e
        for e in records
        if e.service == service
        and e.operation == "pay"
        and e.intent
        and trust.verify(e) == "verified"
    }
    ids = payments.keys()
    mismatches = sum(scope(payments[k]) != indexed[k].entry.scope for k in ids & indexed.keys())
    missing = len(indexed.keys() - ids)
    extra = len(ids - indexed.keys())
    return {
        "state": "verified",
        "head": anchor,
        "entries": len(indexed),
        "missing_actions": missing,
        "unlogged_actions": extra,
        "binding_mismatches": mismatches,
        "complete_window": not (missing or extra or mismatches),
    }, indexed


def annotate(records, cases, trust, sample_path=None, *, archives=None):
    views = {c["id"]: c for c in cases}
    by_id = {e.id: e for e in records}
    services = {p.service for p, _ in trust.pins.values() if p.source == OPERATOR}
    logs = {
        service: audit(records, trust, service, sample_path or location(service))
        for service in {
            e.service for e in records if e.service in services and trust.verify(e) == "verified"
        }
    }
    if archives is not None:
        archives.update(logs)
    for c in views.values():
        for r in c.get("intent", []):
            if "lineage" not in r:
                continue
            e = by_id[r["id"]]
            if e.service not in services or trust.verify(e) != "verified":
                continue
            info, index = logs[e.service]
            data = assess(
                e,
                r,
                by_id.get(r.get("login")),
                trust,
                index.get(e.id),
                info.get("complete_window", False),
            )
            r["transparency"] = {**data, "log": info}
    return [{"service": service, **logs[service][0]} for service in sorted(logs)]
