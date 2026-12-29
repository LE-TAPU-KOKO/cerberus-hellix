"""Controlled action replays. Each permission, confirmation, checkpoint and receipt is signed."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.collector import attest, sign_action
from hellix.ingest import parse, unique
from hellix.intent import reconcile, reference, replay, screen
from hellix.schema import (
    ActionIntent,
    Confirmation,
    Event,
    ExecutionReceipt,
    Permission,
    SessionSignal,
    Target,
    Terms,
)
from hellix.trust import Registry, registry
from lab.contact_signed import b64, collectors, signed
from lab.context_data import ROOT
from lab.context_eval import metrics

PROFILES = {
    "payments": ("pay", 0.05, 0.02),
    "exports": ("export", 0.12, 0.06),
    "degraded": ("grant", 0.1, 0.50),
    "confirmed": ("pay", 0.80, 0.02),
}


def setup(site, extra=()):
    keys, pins = collectors(site)
    for role in ("Continuity", "Confirmation", "Permission", "Audit", *extra):
        k = "FC-" + role
        key = Ed25519PrivateKey.generate()
        pins[k] = {
            "source": role,
            "domain": k,
            "service": site,
            "public_key": b64(key.public_key().public_bytes_raw()),
        }
        keys[k] = key
    return keys, pins


def login(site, keys, index):
    return signed(
        site,
        keys,
        Ed25519PrivateKey.generate(),
        index,
        "team" if site == "exports" else "direct",
        prefix="T",
    )


def action(
    start,
    keys,
    pos,
    scenario="ordinary",
    *,
    verb="pay",
    gap=None,
    changed=False,
    quantity=22,
    prefix="T",
    corroborate=None,
    mutate=None,
):
    idx = f"{start.id}-{pos}"
    session = reference(start)
    now = start.at + timedelta(seconds=15 + 20 * (pos - 1))
    base = {
        "transaction": f"STEP-{idx}",
        "service": start.service,
        "trace": "trace-" + idx,
        "principal": start.principal,
        "origin": start.origin,
    }
    state = {"revoked": "revoked", "changed": "credential_changed"}.get(scenario, "active")
    signal = Event(
        **base,
        id=prefix + "-C-" + idx,
        at=now - timedelta(seconds=6),
        kind="session",
        detail="Continuous session appraisal",
        signal=SessionSignal(
            session=session, sequence=pos + (1 if gap == "sequence" else 0), state=state
        ),
    )
    signal = attest(signal, "FC-Continuity", keys["FC-Continuity"].sign)
    unit = {"pay": "INR-paise", "export": "rows", "grant": "permissions"}[verb]
    scale = 10000 if verb == "pay" else 1
    target = Target(
        verb=verb, resource="asset-" + start.id, recipient="team-7", purpose="scheduled", unit=unit
    )
    expected = Terms(**target.model_dump(), quantity=scale * quantity)
    actual = expected
    if scenario == "recipient":
        actual = expected.model_copy(update={"recipient": "team-9"})
    if scenario == "quantity":
        actual = expected.model_copy(update={"quantity": expected.quantity + scale})
    if scenario == "purpose":
        actual = expected.model_copy(update={"purpose": "emergency"})
    if scenario in ("large", "split"):
        expected = actual = expected.model_copy(
            update={"quantity": scale * (75 if scenario == "large" else 55)}
        )
    period = {
        "observed": now - timedelta(seconds=4),
        "issued": now - timedelta(seconds=2),
        "expires": now + timedelta(seconds=50),
    }
    approval = f"confirm-{start.id}-{pos - 1 if scenario == 'reuse' else pos}"
    c = Confirmation(
        **period,
        issuer="FC-Confirmation",
        approval=approval,
        decision="declined" if scenario == "declined" else "confirmed",
        terms=expected,
    )
    g = Permission(
        **period,
        issuer="FC-Permission",
        policy="scoped-v1",
        decision="deny" if scenario == "denied" else "permit",
        target=target.model_copy(update={"recipient": "team-8"}) if scenario == "scope" else target,
        maximum=scale * 55,
        session_limit=scale * 100,
    )
    request = Event(
        **base,
        id=prefix + "-A-" + idx,
        at=now,
        kind="allow",
        detail="Recorded action authorization",
        operation=actual.verb,
        resource=actual.resource,
        intent=ActionIntent(session=session, requested=actual, checkpoint=signal.id),
    )
    if mutate:
        request, c, g = mutate(request, c, g)
    consent = sign_action(request, c, keys[c.issuer].sign) if gap != "consent" else None
    permission = sign_action(request, g, keys[g.issuer].sign) if gap != "permission" else None
    intent = request.intent.model_copy(update={"consent": consent, "permission": permission})
    request = request.model_copy(update={"intent": intent})
    if corroborate:
        request = corroborate(request)
    request = attest(
        request,
        "FC-Authorization",
        keys["FC-Authorization"].sign,
    )
    executed = actual.model_copy(update={"recipient": "team-12"}) if changed else actual
    effect = Event(
        **base,
        id=prefix + "-R-" + idx,
        at=now + timedelta(seconds=1),
        kind="effect",
        detail="Observed action receipt",
        operation=executed.verb,
        resource=executed.resource,
        receipt=ExecutionReceipt(authorization=request.id, session=session, executed=executed),
    )
    receipt = attest(effect, "FC-Audit", keys["FC-Audit"].sign)
    return (
        ([signal] if gap != "signal" else []) + [request] + ([receipt] if gap != "receipt" else [])
    )


def simulate(site, seed, n=600):
    verb, coerced, missing = PROFILES[site]
    rng = Random(seed)
    keys, pins = setup(site)
    events = []
    truth = {}
    changes = {}
    for i in range(n):
        start = login(site, keys, i)
        events.append(start)
        incident = rng.randrange(1, 5) if rng.random() < 0.32 else 0
        for pos in range(1, 5):
            scenario = "ordinary"
            if pos == incident:
                options = [
                    "recipient",
                    "quantity",
                    "purpose",
                    "declined",
                    "scope",
                    "large",
                    "denied",
                    "revoked",
                    "changed",
                ]
                if pos >= 2:
                    options.append("reuse")
                if pos == 4:
                    options.append("split")
                scenario = "ordinary" if rng.random() < coerced else rng.choice(options)
            elif rng.random() < 0.006:
                scenario = rng.choice(["quantity", "denied", "declined"])
            gap = (
                rng.choice(["permission", "consent", "signal", "sequence"])
                if rng.random() < missing
                else None
            )
            changed = rng.random() < 0.04
            batch = action(
                start,
                keys,
                pos,
                scenario,
                verb=verb,
                gap=gap,
                changed=changed,
                quantity=rng.randrange(19, 24),
            )
            events.extend(batch)
            key = next(e.id for e in batch if e.intent)
            truth[key] = int(pos == incident)
            changes[key] = int(changed)
    return events, Registry(pins), truth, changes


def summarize(labels, decisions):
    review = np.array([r["decision"] == "review" for r in decisions])
    hold = np.array([r["decision"] == "undecided" for r in decisions])
    m = metrics(labels, np.where(hold, np.nan, review.astype(float)), review)
    m.pop("ap")
    false_reasons = Counter(
        r["reason"]
        for y, r in zip(labels, decisions, strict=True)
        if not y and r["decision"] == "review"
    )
    return {
        **m,
        "undecided": int(hold.sum()),
        "deferred_marks": int(labels[hold].sum()),
        "supported_marks": int(labels[~hold & ~review].sum()),
        "reasons": dict(Counter(r["reason"] for r in decisions)),
        "false_reasons": dict(false_reasons),
        "passed": m["recall"] is not None
        and m["recall"] >= 0.80
        and m["background_per_100k"] is not None
        and m["background_per_100k"] <= 1000,
    }


def evaluate(events, trust, labels, changes=None):
    if len({e.service for e in events}) != 1:
        raise ValueError("Expected a single service")
    if any(e.kind in ("allow", "deny") and e.operation != "login" and not e.intent for e in events):
        raise ValueError("Missing action envelope")
    results = list(replay(events, trust))
    if not results or any(trust.verify(e) != "verified" for e in events):
        raise ValueError("Supply authenticated records including actions")
    ids = [e.id for e, _ in results]
    if any(
        not isinstance(d, dict)
        or set(d) != set(ids)
        or any(type(v) != int or v not in (0, 1) for v in d.values())
        for d in ([labels] if changes is None else [labels, changes])
    ):
        raise ValueError("Expected one independent binary outcome per action ID")
    out = {}
    for key in ("all", "first"):
        selected = [(e, row) for e, row in results if key == "all" or row["first"]]
        y = np.array([labels[e.id] for e, row in selected])
        out[key] = {
            mode: summarize(y, [screen(row, mode) for e, row in selected])
            for mode in ("contact", "confirmation", "policy", "continuous")
        }
    effects = defaultdict(list)
    for e in events:
        if e.receipt:
            effects[e.receipt.authorization].append(e)
    receipts = {e.id: reconcile(e, effects[e.id], trust)["state"] for e, row in results}
    out["receipts"] = dict(Counter(receipts.values()))
    if changes is not None:
        out["change_truth"] = sum(changes.values())
        out["change_hits"] = sum(changes[k] for k, v in receipts.items() if v == "changed")
    return out


def demo():
    site = "dispatch.demo"
    keys, pins = setup(site)
    start = login(site, keys, 1)
    records = [start]
    for i, kind in enumerate(
        ("ordinary", "recipient", "ordinary", "split", "reuse", "ordinary", "revoked"), 1
    ):
        records.extend(
            action(start, keys, i, kind, changed=i == 3, gap="consent" if i == 6 else None)
        )
    # Use a separate pin set, even where samples reuse an issuer name.
    with (ROOT / "bench/intent.jsonl").open("x", encoding="utf8") as f:
        for e in records:
            f.write(e.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/intent-collectors.json").open("x", encoding="utf8") as f:
        json.dump(pins, f, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--field", type=Path, nargs=2, metavar=("RECORDS", "LABELS"))
    args = parser.parse_args()
    if args.field:
        a, b = args.field
        print(
            json.dumps(
                evaluate(
                    parse(a.read_text(encoding="utf8")),
                    registry(),
                    json.loads(b.read_text(encoding="utf8"), object_pairs_hook=unique),
                ),
                indent=2,
                allow_nan=False,
            )
        )
    else:
        report = {}
        for i, site in enumerate(PROFILES):
            runs = [evaluate(*simulate(site, 1010 + i + delta)) for delta in (0, 100, 200)]
            report[site] = {"primary": runs[0], "replicates": runs[1:]}
            print(site, runs[0]["first"]["continuous"], flush=True)
        (ROOT / "docs/intent-signed.json").write_text(
            json.dumps(report, allow_nan=False, indent=2) + "\n"
        )
