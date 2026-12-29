"""Controlled trust graphs and signed adversarial audit panels. No operational actions."""

import argparse
import json
from datetime import timedelta
from itertools import combinations, groupby
from pathlib import Path
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.business import mandate_digest
from hellix.collector import sign_action
from hellix.coordination import MODES, PARTIES, WITNESSES, decide, evaluate_rows
from hellix.ingest import parse, unique
from hellix.schema import Assurance, AuditWindow, ControlEdge, OrganizationMap
from hellix.trust import Registry, registry
from lab.business_signed import validated_rows
from lab.contact_signed import signed
from lab.context_data import ROOT
from lab.intent_signed import setup, summarize
from lab.legitimacy_signed import purchase

PROFILES = {
    "standard": (0.05, 0.02, 0.01, 0.02, 0),
    "outsourced": (0.10, 0.50, 0.15, 0.30, 0),
    "minority": (0.10, 0.04, 0.02, 0.04, 1),
    "majority": (0.10, 0.04, 0.02, 0.04, 2),
}
AUDITORS = ("FC-AuditA", "FC-AuditB", "FC-AuditC")
GOOD = AuditWindow(cases=100, errors=2, recent_errors=0)
BAD = AuditWindow(cases=100, errors=10, recent_errors=5)
THIN = AuditWindow(cases=12, errors=0, recent_errors=0)


def authorities(site):
    keys, pins = setup(
        site,
        (
            "Mandates",
            "Payee",
            "Demand",
            "Standing",
            "Callback",
            "Communication",
            "Organization",
            "AuditA",
            "AuditB",
            "AuditC",
        ),
    )
    for name in AUDITORS:
        pins[name]["source"] = "Assurance"
    return keys, pins


def login(site, keys, i):
    return signed(site, keys, Ed25519PrivateKey.generate(), i, "direct", prefix="O")


def link(subject, parent, kind="control"):
    return ControlEdge(subject=subject, parent="org." + parent, kind=kind)


def transaction(
    start,
    keys,
    pos,
    *,
    actor="purchasing",
    conflict=False,
    shared=False,
    missing=False,
    thin=False,
    adverse=False,
    dishonest=(),
    alter=None,
    quantity=12,
    extend=None,
    prefix="O",
):
    def role(statements):
        statements["demand"] = statements["demand"].model_copy(update={"actor": actor})

    def attach(e):
        b = e.intent.business
        context = {
            "observed": e.at - timedelta(seconds=2),
            "issued": e.at - timedelta(seconds=1),
            "expires": e.at + timedelta(seconds=30),
            "digest": mandate_digest(b.mandate),
        }
        edges = [link(k, k + "-unit") for k in PARTIES]
        edges.append(link("org.supplier-unit", "parent"))
        if conflict:
            edges.append(link("org.callback-unit", "parent"))
        if shared:
            edges.extend([link(k, "hosting", "provider") for k in ("standing", "callback")])
        graph = OrganizationMap(**context, issuer="FC-Organization", complete=True, links=edges)
        reports = []
        for i, auditor in enumerate(AUDITORS):
            stats = {k: THIN if thin else GOOD for k in WITNESSES}
            if adverse and not thin:
                stats["demand"] = BAD
            if i in dishonest:
                stats = {k: GOOD for k in WITNESSES}
            reports.append(
                Assurance(**context, issuer=auditor, as_of=start.at - timedelta(days=1), **stats)
            )
        if alter:
            graph, reports = alter(graph, reports)

        def issue(obj):
            return sign_action(e, obj, keys[obj.issuer].sign)

        evidence = b.evidence.model_copy(
            update={
                "organization": None if missing else issue(graph),
                "audits": tuple(issue(x) for x in reports),
            }
        )
        prepared = e.model_copy(
            update={
                "intent": e.intent.model_copy(
                    update={"business": b.model_copy(update={"evidence": evidence})}
                )
            }
        )

        return extend(prepared) if extend else prepared

    return purchase(start, keys, pos, alter=role, prefix=prefix, enrich=attach, quantity=quantity)


def simulate(site, seed, n=240):
    keys, pins = authorities(site)
    hidden, common, gap, thin, liars = PROFILES[site]
    rng = Random(seed)
    events = []
    truth = {}
    for i in range(n):
        start = login(site, keys, i)
        events.append(start)
        for pos in (1, 2):
            marked = rng.random() < 0.10
            visible = marked and rng.random() >= hidden
            reversal = bool(
                i % 2
                and ((visible and rng.random() < 0.70) or (not marked and rng.random() < 0.03))
            )
            conflict = (visible and not reversal) or (not marked and rng.random() < 0.005)
            adverse = (visible and reversal) or (not marked and rng.random() < 0.02)
            actor = (
                f"operator-{i + 1}"
                if i % 2 == 0
                else f"operator-{i - 1}"
                if reversal
                else "purchasing"
            )
            batch = transaction(
                start,
                keys,
                pos,
                actor=actor,
                conflict=conflict,
                adverse=adverse,
                shared=rng.random() < common,
                missing=rng.random() < gap,
                thin=rng.random() < thin,
                dishonest=tuple(range(liars)),
                quantity=rng.randint(6, 33),
            )
            truth[batch[1].id] = int(marked)
            events.extend(batch)
    return events, Registry(pins), truth


def first_appearances(rows):
    """Post-hoc diagnostic. Count prior appearances even in unresolved signed envelopes."""
    known = set()
    fresh = set()
    for _, batch in groupby(rows, key=lambda x: x[0].at):
        seen = set()
        for event, row, _ in batch:
            if row["first"] and event.principal not in known:
                fresh.add(event.id)
            seen.add(event.principal)
            evidence = getattr(event.intent.business, "evidence", None)
            for role in WITNESSES:
                witness = getattr(evidence, role, None)
                if witness:
                    seen.add(witness.actor)
        known.update(seen)
    return fresh


def evaluate(events, trust, labels):
    rows = validated_rows(events, trust, labels, evaluate_rows)
    result = {}
    fresh = first_appearances(rows)
    for scope in ("first", "all", "unseen"):
        selected = [
            (e, row)
            for e, row, _ in rows
            if scope == "all"
            or (scope == "first" and row["first"])
            or (scope == "unseen" and e.id in fresh)
        ]
        y = np.array([labels[e.id] for e, _ in selected])
        result[scope] = {
            mode: summarize(
                y, [decide(r["legitimacy"], r["coordination"], mode) for _, r in selected]
            )
            for mode in MODES
        }
        result[scope]["reversals"] = sum(bool(r["coordination"]["reversals"]) for _, r in selected)
        result[scope]["adverse"] = sum(
            r["coordination"]["panel"]["state"] == "adverse" for _, r in selected
        )
    return result


def stress():
    site = "panel-test"
    keys, pins = authorities(site)
    anchor = login(site, keys, 0)
    buyer = login(site, keys, 1)
    past = [anchor, *transaction(anchor, keys, 1, actor=buyer.principal), buyer]
    cases = []
    for count in range(3):
        for subset in combinations(range(3), count):
            cases.append((f"contrary-{count}", {"dishonest": subset}))
    cases.extend(
        [("thin", {"thin": True}), ("duplicate", {"alter": lambda g, r: (g, [r[0], r[0], r[2]])})]
    )
    results = []
    for case, options in cases:
        batch = transaction(buyer, keys, 1, actor=anchor.principal, adverse=True, **options)
        row = list(evaluate_rows(past + batch, Registry(pins)))[-1][1]["coordination"]
        results.append(
            {
                "case": case,
                "changed": list(options.get("dishonest", ())),
                "panel": row["panel"]["state"],
                "decision": row["decision"],
                "reason": row["reason"],
            }
        )
    return results


def demo():
    site = "meridian.demo"
    keys, pins = authorities(site)
    first = login(site, keys, 0)
    start = login(site, keys, 1)
    events = [first, *transaction(first, keys, 1, actor=start.principal), start]
    for j, opts in enumerate(
        (
            {"conflict": True},
            {"actor": first.principal, "adverse": True, "dishonest": (0,)},
            {"shared": True},
            {"thin": True},
            {"missing": True},
            {"actor": first.principal, "adverse": True, "dishonest": (0, 1)},
            {"adverse": True},
            {},
        ),
        1,
    ):
        events.extend(transaction(start, keys, j, **opts))
    with (ROOT / "bench/coordination.jsonl").open("x", encoding="utf8") as f:
        for e in events:
            f.write(e.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/coordination-collectors.json").open("x", encoding="utf8") as f:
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
        report = {"stress": stress(), "profiles": {}}
        for i, site in enumerate(PROFILES):
            runs = [evaluate(*simulate(site, 1300 + i + offset)) for offset in (0, 100, 200)]
            report["profiles"][site] = {"primary": runs[0], "replicates": runs[1:]}
            print(site, runs[0]["first"]["full"], flush=True)
        (ROOT / "docs/coordination-signed.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n"
        )
