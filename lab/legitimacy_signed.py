"""Independent signed source checks with first-payment and whole-window diagnostics."""

import argparse
import json
from datetime import timedelta
from pathlib import Path
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.business import mandate_digest
from hellix.collector import sign_action
from hellix.deception import cues
from hellix.ingest import parse, unique
from hellix.legitimacy import MODES, decide, evaluate_rows
from hellix.schema import Callback, Communication, Corroboration, Demand, Standing
from hellix.trust import Registry, registry
from lab.business_signed import payment, validated_rows
from lab.contact_signed import signed
from lab.context_data import ROOT
from lab.intent_signed import setup, summarize

PROFILES = {
    "standard": (0.05, 0.02, 0.01, 0.004),
    "onboarding": (0.10, 0.25, 0.03, 0.015),
    "shared": (0.12, 0.06, 0.60, 0.006),
    "collusion": (0.80, 0.04, 0.05, 0.004),
}
CONFLICTS = ("cancelled", "amount", "suspended", "denied", "multiple")


def authorities(site):
    return setup(site, ("Mandates", "Payee", "Demand", "Standing", "Callback", "Communication"))


def login(site, keys, i):
    return signed(site, keys, Ed25519PrivateKey.generate(), i, "direct", prefix="L")


def purchase(
    start,
    keys,
    pos,
    case="clean",
    *,
    missing=None,
    shared=False,
    pressure=False,
    req=None,
    alter=None,
    quantity=10,
    prior="ordinary",
    prefix="L",
    enrich=None,
):
    def attach(e):
        b = e.intent.business
        m = b.mandate
        times = {
            "observed": e.at - timedelta(seconds=2),
            "issued": e.at - timedelta(seconds=1),
            "expires": e.at + timedelta(seconds=20),
            "digest": mandate_digest(m),
        }
        terms = m.terms
        if case == "amount":
            terms = terms.model_copy(update={"quantity": terms.quantity + 1500})
        statements = {
            "demand": Demand(
                **times,
                issuer="FC-Demand",
                actor="purchasing",
                roots=("inventory",),
                requisition=req or "req-" + e.id,
                supplier=m.supplier,
                terms=terms,
                recorded=m.issued - timedelta(days=1),
                state="cancelled" if case in ("cancelled", "multiple") else "approved",
            ),
            "standing": Standing(
                **times,
                issuer="FC-Standing",
                actor="registry",
                roots=("registry-file",),
                enrolled=m.issued - timedelta(days=75),
                supplier=m.supplier,
                state="suspended" if case == "suspended" else "active",
            ),
            "callback": Callback(
                **times,
                issuer="FC-Callback",
                actor="verifier",
                roots=("inventory" if shared else "verified-address-book",),
                established=m.issued - timedelta(days=50),
                channel="office-line",
                result="denied" if case in ("denied", "multiple") else "confirmed",
            ),
            "communication": Communication(
                **times,
                issuer="FC-Communication",
                signals=cues("Urgent. Do not call." if pressure else "Purchase schedule attached."),
            ),
        }
        if alter:
            alter(statements)
        evidence = Corroboration(
            **{
                k: sign_action(e, s, keys[s.issuer].sign)
                for k, s in statements.items()
                if k != missing
            }
        )
        prepared = e.model_copy(
            update={
                "intent": e.intent.model_copy(
                    update={"business": b.model_copy(update={"evidence": evidence})}
                )
            }
        )

        return enrich(prepared) if enrich else prepared

    return payment(start, keys, pos, prior, quantity=quantity, prefix=prefix, corroborate=attach)


def simulate(site, seed, n=300):
    keys, pins = authorities(site)
    aligned, loss, dependency, error = PROFILES[site]
    rng = Random(seed)
    events = []
    truth = {}
    for i in range(n):
        start = login(site, keys, i)
        events.append(start)
        for pos in (1, 2):
            marked = rng.random() < 0.10
            conflict = rng.random() < (1 - aligned if marked else error)
            kind = rng.choice(CONFLICTS) if conflict else "clean"
            missing = (
                rng.choice(("demand", "standing", "callback")) if rng.random() < loss else None
            )
            batch = purchase(
                start,
                keys,
                pos,
                kind,
                missing=missing,
                shared=rng.random() < dependency,
                pressure=rng.random() < (0.55 if marked else 0.02),
                quantity=rng.randint(6, 35),
            )
            events.extend(batch)
            truth[batch[1].id] = int(marked)
    return events, Registry(pins), truth


def evaluate(events, trust, labels):
    rows = validated_rows(events, trust, labels, evaluate_rows)
    result = {}
    for scope in ("first", "all"):
        selected = [(e, row) for e, row, _ in rows if scope == "all" or row["first"]]
        y = np.array([labels[e.id] for e, _ in selected])
        result[scope] = {
            mode: summarize(y, [decide(r["business"], r["legitimacy"], mode) for _, r in selected])
            for mode in MODES
        }
        result[scope]["shared"] = sum(bool(r["legitimacy"]["overlap"]) for _, r in selected)
    return result


def demo():
    site = "purchasing.demo"
    keys, pins = authorities(site)
    start = login(site, keys, 1)
    events = [start]
    for pos, kind in enumerate(
        ("denied", "clean", "amount", "suspended", "clean", "clean", "cancelled", "clean"), 1
    ):
        events.extend(
            purchase(
                start,
                keys,
                pos,
                kind,
                shared=pos == 5,
                pressure=pos in (1, 6),
                missing="callback" if pos == 8 else None,
            )
        )
    with (ROOT / "bench/legitimacy.jsonl").open("x", encoding="utf8") as f:
        for e in events:
            f.write(e.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/legitimacy-collectors.json").open("x", encoding="utf8") as f:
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
        for i, site in enumerate(PROFILES):
            runs = [evaluate(*simulate(site, 1200 + i + offset)) for offset in (0, 100, 200)]
            report[site] = {"primary": runs[0], "replicates": runs[1:]}
            print(site, runs[0]["first"]["full"], flush=True)
        (ROOT / "docs/legitimacy-signed.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n"
        )
