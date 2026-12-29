"""New-service payment fixtures and local field evaluation with independent outcomes."""

import argparse
import json
from datetime import timedelta
from pathlib import Path
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.business import decide, evaluate_rows, mandate_digest
from hellix.collector import sign_action, sign_mandate
from hellix.ingest import parse, unique
from hellix.schema import BusinessIntent, Mandate, MandateStatus, Ownership
from hellix.trust import Registry, registry
from lab.contact_signed import signed
from lab.context_data import ROOT
from lab.intent_signed import action, setup, summarize

PROFILES = {
    "routine": (0.05, 0.04, 0.004, 0.02),
    "amendments": (0.10, 0.35, 0.012, 0.04),
    "disrupted": (0.08, 0.08, 0.005, 0.50),
    "aligned": (0.80, 0.04, 0.004, 0.02),
}
CONFLICTS = ("redirect", "owner", "amount", "supplier", "withdrawn", "both")
MODES = ("legacy", "mandate", "owner", "combined")


def authorities(site):
    return setup(site, ("Mandates", "Payee"))


def login(site, keys, idx):
    return signed(site, keys, Ed25519PrivateKey.generate(), idx, "direct", prefix="B")


def payment(
    start,
    keys,
    pos,
    case="ordinary",
    *,
    gap=None,
    order=None,
    alter=None,
    quantity=10,
    prefix="B",
    corroborate=None,
):
    def attach(e, c, g):
        expected = e.intent.requested
        supplier = "supplier-7"
        order_id = order or f"job-{start.id}-{pos}"
        if case in ("redirect", "both", "superseded"):
            expected = expected.model_copy(update={"recipient": "team-2"})
        if case == "amount":
            expected = expected.model_copy(update={"quantity": expected.quantity - 5000})
        prior = Mandate(
            issuer="FC-Mandates",
            order=order_id,
            service=e.service,
            principal=e.principal,
            observed=start.at - timedelta(hours=9),
            issued=start.at - timedelta(hours=8),
            expires=start.at + timedelta(days=1),
            revision=2 if case == "amended" else 1,
            supplier="supplier-5" if case == "supplier" else supplier,
            terms=expected,
        )
        if case == "late":
            prior = prior.model_copy(update={"issued": e.at - timedelta(seconds=4)})
        prior = sign_mandate(prior, keys[prior.issuer].sign)
        times = {
            "observed": e.at - timedelta(seconds=2),
            "issued": e.at - timedelta(seconds=1),
            "expires": e.at + timedelta(seconds=30),
        }
        status = MandateStatus(
            issuer=prior.issuer,
            **times,
            digest=mandate_digest(prior),
            state=case if case in ("superseded", "consumed", "withdrawn") else "current",
        )
        outcome = gap if gap in ("close", "unavailable") else "match"
        owner = Ownership(
            issuer="FC-Payee",
            **times,
            account=e.intent.requested.recipient,
            outcome=outcome,
            holder=None
            if outcome != "match"
            else "supplier-8"
            if case in ("owner", "both")
            else supplier,
        )
        if alter:
            prior, status, owner = alter(prior, status, owner)
        business = BusinessIntent(
            order=order_id, supplier=supplier, mandate=prior if gap != "mandate" else None
        )

        def envelope(b):
            return e.model_copy(update={"intent": e.intent.model_copy(update={"business": b})})

        base = envelope(business)
        status = sign_action(base, status, keys[status.issuer].sign) if gap != "status" else None
        owner = sign_action(base, owner, keys[owner.issuer].sign) if gap != "owner" else None
        return envelope(business.model_copy(update={"status": status, "ownership": owner})), c, g

    return action(
        start, keys, pos, prefix=prefix, quantity=quantity, mutate=attach, corroborate=corroborate
    )


def simulate(profile, seed, n=400):
    aligned, amend, error, missing = PROFILES[profile]
    keys, pins = authorities(profile)
    rng = Random(seed)
    events = []
    labels = {}
    for i in range(n):
        start = login(profile, keys, i)
        events.append(start)
        for j in (1, 2):
            incident = rng.random() < 0.10
            case = "ordinary"
            if incident:
                if rng.random() >= aligned:
                    case = rng.choice(CONFLICTS)
            elif rng.random() < error:
                case = rng.choice(CONFLICTS)
            elif rng.random() < amend:
                case = rng.choice(("superseded", "amended"))
            gap = (
                rng.choice(("close", "unavailable", "status", "mandate", "owner"))
                if rng.random() < missing
                else None
            )
            batch = payment(start, keys, j, case, gap=gap, quantity=rng.randint(8, 29))
            events.extend(batch)
            labels[batch[1].id] = int(incident)
    return events, Registry(pins), labels


def validated_rows(events, trust, labels, evaluator):
    if len({e.service for e in events}) != 1 or any(trust.verify(e) != "verified" for e in events):
        raise ValueError("Expected one authenticated service")
    if any(
        e.kind in ("allow", "deny")
        and e.operation != "login"
        and (
            not e.intent
            or e.intent.requested.verb != "pay"
            or e.operation != "pay"
            or not e.principal
        )
        for e in events
    ):
        raise ValueError("Expected scoped payment authorizations")
    rows = list(evaluator(events, trust))
    if (
        not rows
        or not isinstance(labels, dict)
        or set(labels) != {e.id for e, _, _ in rows}
        or any(type(y) != int or y not in (0, 1) for y in labels.values())
    ):
        raise ValueError("Expected one independent binary label per payment")
    return rows


def evaluate(events, trust, labels):
    rows = validated_rows(events, trust, labels, evaluate_rows)
    result = {}
    for scope in ("first", "all"):
        selected = [(e, row) for e, row, _ in rows if scope == "all" or row["first"]]
        y = np.array([labels[e.id] for e, _ in selected])
        result[scope] = {
            mode: summarize(y, [decide(r, r["business"], mode) for _, r in selected])
            for mode in MODES
        }
    return result


def demo():
    site = "supplies.demo"
    keys, pins = authorities(site)
    start = login(site, keys, 1)
    records = [start]
    for j, case in enumerate(
        ("both", "ordinary", "owner", "amount", "superseded", "amended", "ordinary", "withdrawn"), 1
    ):
        records.extend(payment(start, keys, j, case, gap="close" if j == 7 else None))
    with (ROOT / "bench/business.jsonl").open("x", encoding="utf8") as f:
        for event in records:
            f.write(event.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/business-collectors.json").open("x", encoding="utf8") as f:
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
                allow_nan=False,
                indent=2,
            )
        )
    else:
        report = {}
        for i, profile in enumerate(PROFILES):
            runs = [evaluate(*simulate(profile, 1100 + i + offset)) for offset in (0, 100, 200)]
            report[profile] = {"primary": runs[0], "replicates": runs[1:]}
            print(profile, runs[0]["first"]["combined"], flush=True)
        (ROOT / "docs/business-signed.json").write_text(
            json.dumps(report, allow_nan=False, indent=2) + "\n"
        )
