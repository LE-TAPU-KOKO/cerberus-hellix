"""Matched trials, demonstration and independent field evaluation of provenance assertions."""

import argparse
import json
from datetime import timedelta
from itertools import combinations
from pathlib import Path
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.collector import sign_action
from hellix.ingest import parse, unique
from hellix.lineage import decide, evaluate_rows
from hellix.schema import Lineage
from hellix.trust import Registry, registry
from lab.business_signed import validated_rows
from lab.contact_signed import b64, signed
from lab.context_data import ROOT
from lab.coordination_signed import BAD, GOOD, authorities, first_appearances, link, transaction
from lab.intent_signed import summarize

NAMES = tuple("registry-" + k for k in "ABCDE")
PROFILES = ("intact", "two", "three", "copied", "loss")


def setup(service, copied=False):
    keys, pins = authorities(service)
    for i, name in enumerate(NAMES):
        key = Ed25519PrivateKey.generate()
        keys[name] = key
        root = 0 if copied and i < 3 else i
        pins[name] = {
            "domain": name,
            "source": "Lineage",
            "roots": ["origin-" + str(root)],
            "service": service,
            "public_key": b64(key.public_key().public_bytes_raw()),
        }
    return keys, pins


def login(site, keys, index):
    return signed(site, keys, Ed25519PrivateKey.generate(), index, "direct", prefix="N")


def payment(
    start,
    keys,
    pins,
    *,
    actor="purchasing",
    conflict=False,
    adverse=False,
    hide=(),
    invent=(),
    missing=(),
    modify=None,
    prior_conflict=False,
    prefix="N",
):
    def extend(event):
        b = event.intent.business
        old = b.evidence
        statements = []
        for i, name in enumerate(NAMES):
            if i in missing:
                continue
            links = tuple(x for x in old.organization.links if x.subject != "org.callback-unit")
            if (conflict and i not in hide) or i in invent:
                links = (*links, link("org.callback-unit", "parent"))
            report = Lineage(
                **old.organization.model_dump(exclude={"signature", "issuer", "links"}),
                links=links,
                roots=pins[name]["roots"],
                issuer=name,
                as_of=start.at - timedelta(days=2),
                demand=BAD if adverse and i not in hide else GOOD,
                standing=GOOD,
                callback=GOOD,
            )
            if modify:
                report = modify(i, report)
            statements.append(sign_action(event, report, keys[name].sign))
        evidence = old.model_copy(update={"lineage": tuple(statements)})
        intent = event.intent.model_copy(
            update={"business": b.model_copy(update={"evidence": evidence})}
        )
        return event.model_copy(update={"intent": intent})

    return [
        start,
        *transaction(
            start, keys, 1, actor=actor, extend=extend, prefix=prefix, conflict=prior_conflict
        ),
    ]


def chain(site, keys, pins, index, size=3, broken=False, **options):
    events = []
    for j in range(size):
        tail = j == size - 1
        witness = index if tail else index + j + 1
        actor = "purchasing" if size == 1 or (broken and j == 0) else f"operator-{witness}"
        events.extend(
            payment(
                login(site, keys, index + j), keys, pins, actor=actor, **(options if tail else {})
            )
        )
    return events


def demo():
    site = "atlas.demo"
    keys, pins = setup(site)
    events = []
    for i, (length, options) in enumerate(
        [
            (1, {"conflict": True, "hide": (0, 1)}),
            (3, {"adverse": True, "hide": (0, 1)}),
            (5, {"adverse": True}),
            (3, {}),
            (1, {"conflict": True, "hide": (0, 1, 2)}),
            (1, {"missing": (2, 3, 4)}),
            (1, {"invent": (2,)}),
            (1, {}),
        ]
    ):
        events.extend(chain(site, keys, pins, 10 * i, length, **options))
    with (ROOT / "bench/lineage.jsonl").open("x", encoding="utf8") as f:
        for e in events:
            f.write(e.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/lineage-collectors.json").open("x", encoding="utf8") as f:
        json.dump(pins, f, indent=2)


def simulate(profile, seed, n=120):
    site = f"{profile}.trial"
    keys, pins = setup(site, profile == "copied")
    rng = Random(seed)
    events = []
    labels = {}
    focal = set()
    for i in range(n):
        marked = rng.random() < 0.20
        visible = marked and rng.random() >= 0.05
        ring = visible and rng.random() < 0.50
        conflict = (visible and not ring) or (not marked and rng.random() < 0.005)
        benign = not marked and rng.random() < 0.04
        broken = not marked and not benign and rng.random() < 0.35
        size = rng.randint(3, 5) if ring or benign or broken else 1
        loss = [k for k in range(5) if rng.random() < 0.30]
        hidden = {"two": (0, 1), "three": (0, 1, 2)}.get(profile, ())
        batch = chain(
            site,
            keys,
            pins,
            i * 5,
            size,
            broken,
            conflict=conflict,
            adverse=ring,
            hide=hidden,
            missing=loss if profile == "loss" else (),
        )
        events.extend(batch)
        for event in batch:
            if event.intent:
                labels[event.id] = 0
        labels[batch[-2].id] = int(marked)
        focal.add(batch[-2].id)
    return events, Registry(pins), labels, focal


def evaluate(events, trust, labels, focal=None):
    rows = validated_rows(events, trust, labels, evaluate_rows)
    fresh = first_appearances(rows)
    scopes = {
        "all": rows,
        "first": [r for r in rows if r[1]["first"]],
        "unseen": [r for r in rows if r[0].id in fresh],
    }
    if focal is not None:
        scopes["focal"] = [r for r in rows if r[0].id in focal]
    results = {}
    for name, selected in scopes.items():
        y = np.asarray([labels[e.id] for e, _, _ in selected])
        summary = {}
        for mode in ("baseline", "maps", "full"):
            values = [
                dict(zip(("decision", "reason"), decide(row, mode), strict=True))
                for _, row, _ in selected
            ]
            scores = summarize(y, values)
            scores["passed"] = scores["passed"] and scores["scored"] >= 0.80 * len(y)
            summary[mode] = scores
        summary["cycles"] = sum(bool(r["lineage"]["cycles"]) for _, r, _ in selected)
        results[name] = summary
    return results


def related():
    trials = []
    for copied in (False, True):
        site = "overlap.trial"
        keys, pins = setup(site, copied)
        start = login(site, keys, 1)
        for kind, opts in (
            ("fabrication", {"invent": (0, 1, 2)}),
            ("omission", {"conflict": True, "hide": (0, 1, 2)}),
        ):
            batch = payment(start, keys, pins, **opts)
            row = next(evaluate_rows(batch, Registry(pins)))[1]["lineage"]
            trials.append(
                {
                    "shared": copied,
                    "condition": kind,
                    "decision": row["decision"],
                    "votes": row["panel"]["conflicts"][0]["votes"],
                }
            )
    return trials


def stress():
    site = "matched.demo"
    keys, pins = setup(site)
    start = login(site, keys, 1)
    out = []
    for n in range(4):
        for subset in combinations(range(5), n):
            for condition, opts in (
                ("omission", {"conflict": True, "hide": subset}),
                ("fabrication", {"invent": subset}),
            ):
                batch = payment(start, keys, pins, **opts)
                result = next(evaluate_rows(batch, Registry(pins)))[1]["lineage"]
                out.append(
                    {"condition": condition, "changed": subset, "decision": result["decision"]}
                )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--field", type=Path, nargs=2, metavar=("RECORDS", "LABELS"))
    args = parser.parse_args()
    if args.field:
        records, labels = args.field
        print(
            json.dumps(
                evaluate(
                    parse(records.read_text(encoding="utf8")),
                    registry(),
                    json.loads(labels.read_text(encoding="utf8"), object_pairs_hook=unique),
                ),
                allow_nan=False,
                indent=2,
            )
        )
    else:
        results = {"stress": stress(), "related": related(), "profiles": {}}
        for profile in PROFILES:
            runs = [evaluate(*simulate(profile, seed)) for seed in (1400, 1401, 1402)]
            results["profiles"][profile] = runs
            print(profile, runs[0]["focal"]["full"], flush=True)
        (ROOT / "docs/lineage-signed.json").write_text(
            json.dumps(results, allow_nan=False, indent=2) + "\n"
        )
