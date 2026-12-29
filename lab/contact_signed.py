"""Offline signed first-contact replays, independent of the public proxy study."""

import argparse
import base64
import hashlib
import json
import secrets
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.collector import attest, device_proof, sign_context
from hellix.contact import decide, replay
from hellix.domain import encode, predict, primary
from hellix.ingest import parse, unique
from hellix.schema import EnrollmentAssertion, Event, ProvenanceAssertion, RelationshipAssertion
from hellix.trust import Registry, registry
from lab.context_data import ROOT
from lab.context_eval import metrics


def b64(b):
    return base64.b64encode(b).decode("ascii")


def collectors(site):
    keys = {
        "FC-" + role: Ed25519PrivateKey.generate()
        for role in ("Provenance", "Enrollment", "Relationships", "Authorization")
    }
    pins = {
        name: {
            "source": name[3:],
            "service": site,
            "domain": name,
            "public_key": b64(k.public_key().public_bytes_raw()),
        }
        for name, k in keys.items()
    }
    return keys, pins


def signed(
    site, keys, key, idx, scenario, *, nonce=None, asset=None, mutate=None, user=None, prefix="P"
):
    now = datetime(2026, 12, 1, tzinfo=UTC) + timedelta(seconds=idx * 30)
    asset = asset or f"workstation-{idx}"
    user = user or f"operator-{idx}"
    e = Event(
        id=f"{prefix}-{idx}",
        at=now,
        transaction=f"CONTACT-{idx}",
        service=site,
        trace=f"trace-{idx}",
        principal=user,
        origin=asset,
        operation="login",
        kind="allow",
        detail="Synthetic first-contact replay",
    )
    challenge = nonce or secrets.token_hex(32)
    raw = key.public_key().public_bytes_raw()
    proof = device_proof(e, asset, challenge, key.sign)
    period = {
        "observed": now - timedelta(seconds=5),
        "issued": now - timedelta(seconds=3),
        "expires": now + timedelta(seconds=45),
    }
    match = {"asset": asset, "fingerprint": hashlib.sha256(raw).hexdigest()}
    p = ProvenanceAssertion(
        **period,
        asset=asset,
        issuer="FC-Provenance",
        appraisal="failed" if scenario == "failed" else "accepted",
        public_key=b64(raw),
        challenge=challenge,
        proof=proof,
    )
    old = now - timedelta(days=45)
    fresh = now - timedelta(minutes=30)
    history = [{"action": "bind", "at": old}, {"action": "renew", "at": old + timedelta(days=15)}]
    if scenario == "revoked":
        history.append({"action": "revoke", "at": fresh})
    if scenario in ("recovery", "unassigned"):
        history.append({"action": "recover", "at": fresh})
    if scenario == "absent":
        history = []
    if scenario == "onboard":
        history = [{"action": "bind", "at": fresh}]
    a = EnrollmentAssertion(
        **period, **match, issuer="FC-Enrollment", complete=True, history=history
    )
    edges = [{"kind": "assignment", "subject": user, "target": asset, "start": old}]
    if scenario == "team":
        edges = [
            {"kind": "membership", "subject": user, "target": "operations", "start": old},
            {"kind": "allocation", "subject": "operations", "target": asset, "start": old},
        ]
    if scenario in ("absent", "unassigned", "expired"):
        edges = [
            {"kind": "assignment", "subject": user, "target": asset, "start": old, "end": fresh}
        ]
    if scenario == "stale":
        period["observed"] = now - timedelta(hours=1)
    g = RelationshipAssertion(
        **period, **match, issuer="FC-Relationships", edges=edges, complete=scenario != "partial"
    )
    claims = {"provenance": p, "enrollment": a, "relationships": g}
    if mutate:
        mutate(claims)
    data = {k: sign_context(e, v, keys[v.issuer].sign) for k, v in claims.items() if v is not None}
    return attest(e.model_copy(update=data), "FC-Authorization", keys["FC-Authorization"].sign)


# Matched generative mechanisms. The same signed facts may occur in either class.
SITES = {
    "managed": (901, 0.05, 0.02, 0.05),
    "workshop": (902, 0.80, 0.04, 0.12),
    "interrupted": (903, 0.4, 0.48, 0.15),
    "valid": (904, 0.15, 0.02, 0.85),
}


def simulate(site, n=2000, *, replicate=0):
    seed, sharing, outage, stolen = SITES[site]
    rng = Random(seed + 100 * replicate)
    keys, pins = collectors(site)
    devices = {}
    events = []
    truth = {}
    for i in range(n):
        incident = rng.random() < 0.08
        team = rng.random() < sharing
        asset = f"pool-{rng.randrange(16)}" if team else f"station-{i}"
        if asset not in devices:
            devices[asset] = Ed25519PrivateKey.generate()
        if incident and rng.random() >= stolen:
            scenario = rng.choice(["failed", "revoked", "unassigned", "absent", "expired"])
            if team and scenario in ("failed", "revoked", "absent"):
                # A device with a different lifecycle gets a distinct key.
                asset = f"visitor-{i}"
                devices[asset] = Ed25519PrivateKey.generate()
        elif incident:
            scenario = "team" if team else "direct"
        else:
            scenario = rng.choices(
                [
                    "team" if team else "direct",
                    "onboard",
                    "recovery",
                    "unassigned",
                    "revoked",
                    "failed",
                ],
                weights=[895, 65, 32, 4, 2, 2],
            )[0]
        if rng.random() < outage:
            scenario = rng.choice(["partial", "stale"])
        event = signed(site, keys, devices[asset], i, scenario, asset=asset)
        events.append(event)
        truth[event.id] = int(incident)
    return events, Registry(pins), truth


def ceiling(rows, y):
    """In-sample fractional oracle over the discrete evidence available to this rule."""
    cells = Counter()
    hits = Counter()
    for row, label in zip(rows, y, strict=True):
        key = tuple(
            row.get(k)
            for k in (
                "stage",
                "reason",
                "appraisal",
                "binding",
                "relationship",
                "recent_recovery",
                "changes",
            )
        ) + (row.get("age_seconds") is not None and row["age_seconds"] < 86400,)
        cells[key] += 1
        hits[key] += int(label)
    if not hits.total() or cells.total() == hits.total():
        return None
    goods = cells - hits
    left = goods.total() * 0.01
    maximum = 0.0
    for key in sorted(
        cells, key=lambda k: hits[k] / goods[k] if goods[k] else float("inf"), reverse=True
    ):
        fraction = min(1.0, left / goods[key]) if goods[key] else 1.0
        maximum += fraction * hits[key]
        left -= fraction * goods[key]
    return {
        "cells": len(cells),
        "mixed_marks": sum(hits[k] for k in goods),
        "optimistic_recall": maximum / hits.total(),
    }


def evaluate(events, trust, labels):
    if len({e.service for e in events}) != 1 or len({e.id for e in events}) != len(events):
        raise ValueError("Expected one service with unique IDs")
    judged = list(replay(events, trust))
    if len(judged) != len(events):
        raise ValueError("Only signed login events with principal and origin are eligible")
    ordered = [e for e, _ in judged]
    x = np.asarray(
        list(
            encode(
                (
                    int(e.at.replace(microsecond=0).timestamp()) - 946684800,
                    e.principal,
                    e.origin_group,
                    e.origin,
                )
                for e in ordered
            )
        ),
        dtype=np.float32,
    )
    s, _ = predict(primary(), x)
    if (
        not isinstance(labels, dict)
        or set(labels) != {e.id for e in events}
        or any(type(v) != int or v not in (0, 1) for v in labels.values())
    ):
        raise ValueError("Every login requires one independent binary outcome")
    y = np.array([labels[e.id] for e in ordered])
    first = np.array([row["first"] for _, row in judged])
    if not np.array_equal(first, x[:, 0] == 1):
        raise ValueError("Inconsistent first observation")
    out = {}
    for name, mask in [("all", np.ones(len(y), bool)), ("first", first)]:
        out[name] = {
            "behavior": {**metrics(y[mask], s[mask], s[mask] > primary()["cutoff"]), "undecided": 0}
        }
        out[name]["oracle"] = ceiling(
            [r for (_, r), keep in zip(judged, mask, strict=True) if keep], y[mask]
        )
        for mode in ("proof", "enrollment", "full"):
            rows = [decide(row, mode) for (_, row), keep in zip(judged, mask, strict=True) if keep]
            flags = np.array([r["decision"] == "review" for r in rows])
            held = np.array([r["decision"] == "undecided" for r in rows])
            values = np.where(held, np.nan, flags.astype(float))
            m = metrics(y[mask], values, flags)
            m.pop("ap")
            out[name][mode] = {
                **m,
                "undecided": int(held.sum()),
                "undecided_marks": int(y[mask][held].sum()),
                "supported_marks": int(y[mask][~flags & ~held].sum()),
                "reasons": dict(Counter(r["reason"] for r in rows)),
            }
        out[name]["linked"] = sum(
            1 for (_, r), keep in zip(judged, mask, strict=True) if keep and r["stage"] == "linked"
        )
    return out


def demo():
    keys, pins = collectors("assembly.demo")
    registry_file = ROOT / "bench/demo-collectors.json"
    original = json.loads(registry_file.read_text())
    if set(pins) & set(original):
        raise ValueError("Demo pins already exist")
    records = [
        signed("assembly.demo", keys, Ed25519PrivateKey.generate(), i, mode)
        for i, mode in enumerate(["direct", "team", "recovery", "partial", "revoked"], 1)
    ]
    with (ROOT / "bench/contact.jsonl").open("x", encoding="utf8") as f:
        for e in records:
            f.write(e.model_dump_json(exclude_none=True) + "\n")
    registry_file.write_text(json.dumps({**original, **pins}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--field", type=Path, nargs=2, metavar=("LOGINS", "LABELS"))
    args = parser.parse_args()
    if args.field:
        logins, labels = args.field
        print(
            json.dumps(
                evaluate(
                    parse(logins.read_text(encoding="utf8")),
                    registry(),
                    json.loads(labels.read_text(encoding="utf8"), object_pairs_hook=unique),
                ),
                indent=2,
                allow_nan=False,
            )
        )
    else:
        results = {}
        for site in SITES:
            results[site] = evaluate(*simulate(site))
            print(site, results[site]["first"]["full"], flush=True)
        (ROOT / "docs/contact-signed.json").write_text(
            json.dumps(results, allow_nan=False, indent=2) + "\n"
        )
