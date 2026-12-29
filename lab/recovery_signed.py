"""Closed-window recovery trials. Truth only enters the simulation and scoring."""

import json
import sqlite3
from contextlib import closing
from datetime import timedelta
from itertools import combinations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import recovery as rec
from hellix import transparency as log
from hellix.coordination import PARTIES
from hellix.lineage import evaluate_rows
from hellix.trust import ROOT, Registry
from lab.contact_signed import b64, signed
from lab.coordination_signed import link
from lab.transparency_signed import OP, STAGES, checkpoint, scenario
from lab.transparency_signed import setup as previous

SECOND = timedelta(seconds=1)


def setup(site):
    keys, pins = previous(site)
    for role in rec.ROLES:
        key = keys[role] = Ed25519PrivateKey.generate()
        pins[role] = {
            "service": site,
            "domain": "source-" + role,
            "source": role,
            "public_key": b64(key.public_key().public_bytes_raw()),
        }
    return keys, pins


def login(site, keys, i):
    return signed(site, keys, Ed25519PrivateKey.generate(), i, "direct", prefix="Y")


def snapshot(keys, pins, cases):
    """Each case specifies a signed action and the observations made at three sources.
    None means no index entry, '?' means entry without available observation.
    """
    site = cases[0][0].service
    opened = min(e.at for e, *_ in cases) - SECOND
    closed = max(e.at for e, *_ in cases) + 2 * SECOND
    proofs = {}
    manifests = {}
    roster = log.roster(Registry(pins), site)
    for j, role in enumerate(rec.ROLES):
        entries = []
        for e, answers, copies in cases:
            answer = answers[j]
            if answer is None:
                continue
            common = {"authorization": e.id, "scope": log.scope(e)}
            ref = None
            original = copies.get(j)
            if answer != "?":
                links = tuple(link(k, k + "-unit") for k in PARTIES) + (
                    link("org.supplier-unit", "parent"),
                )
                if answer:
                    links += (link("org.callback-unit", "parent"),)
                proof = rec.Observation(
                    **common,
                    service=site,
                    issuer=role,
                    observed=e.at + SECOND,
                    complete=True,
                    links=links,
                    original=original,
                )
                ref = rec.commit(proof)
                proofs[ref] = proof
            entries.append(rec.Pointer(**common, at=e.at, reference=ref, backup=bool(original)))
        manifest = rec.seal(
            rec.Inventory(
                service=site,
                issuer=role,
                opened=opened,
                closed=closed,
                issued=closed,
                roster=roster,
                entries=tuple(entries),
            ),
            keys[role].sign,
        )
        pins[role]["log_head"] = rec.commit(manifest)
        manifests[role] = manifest
    trust = Registry(pins)
    books = {k: (m, rec.authenticate(m, site, k, trust)) for k, m in manifests.items()}
    return trust, books, proofs


def demo():
    site = "harbor.demo"
    keys, pins = setup(site)
    trust = Registry(pins)
    events = []
    chain = []
    cases = []
    with closing(sqlite3.connect(":memory:")) as db:
        for i, (kind, size, stage, answers) in enumerate(
            [
                ("omission", 3, "delivery", (True, True, True)),
                ("omission", 5, "intact", (True, True, True)),
                ("fabrication", 0, "delivery", (False, False, False)),
                ("omission", 3, "registration", (False, True, True)),
                ("fabrication", 3, "intact", (False, False, False)),
                ("fabrication", 0, "intact", (False, False, False)),
                ("omission", 0, "intact", (True, True, True)),
                ("fabrication", 0, "intact", (False, None, None)),
                ("fabrication", 0, "intact", (False, False, "?")),
            ]
        ):
            original, sent = scenario(
                login(site, keys, i),
                keys,
                pins,
                kind,
                tuple(range(size)),
                stage,
                drop=(1,) if i == 2 else None,
                prefix="Y",
            )
            hidden = i in (6, 7)
            e = original[2]
            cases.append((e, answers, {0: e, 1: e} if hidden else {}))
            if not hidden:
                events.extend(sent)
                chain.append(checkpoint(e, keys, trust, db, chain[-1].entry if chain else None))
    pins[OP]["log_head"] = log.head(chain[-1].entry)
    trust, books, proofs = snapshot(keys, pins, cases)
    log.check(chain, site, trust, pins[OP]["log_head"])
    base = ROOT / "bench/recovery"
    base.mkdir()
    for name, obj in {**proofs, **{k: m for k, (m, _) in books.items()}}.items():
        with (base / (name + ".json")).open("x", encoding="utf8") as f:
            f.write(obj.model_dump_json(exclude_none=True) + "\n")
    for name, records in (("recovery", events), ("recovery-log", chain)):
        with (ROOT / f"bench/{name}.jsonl").open("x", encoding="utf8") as f:
            for item in records:
                f.write(item.model_dump_json(exclude_none=True) + "\n")
    with (ROOT / "bench/recovery-collectors.json").open("x", encoding="utf8") as f:
        json.dump(pins, f, indent=2)


def score(summary, policy, conflict, decision, reads=0, copies=0):
    counts = summary.setdefault(
        policy,
        {
            "correct": 0,
            "wrong_support": 0,
            "false_review": 0,
            "undecided": 0,
            "reads": 0,
            "copies": 0,
        },
    )
    if decision == "undecided":
        counts["undecided"] += 1
    elif decision == ("review" if conflict else "supported"):
        counts["correct"] += 1
    else:
        counts["wrong_support" if conflict else "false_review"] += 1
    counts["reads"] += reads
    counts["copies"] += copies


def study():
    site = "harbor.trial"
    keys, pins = setup(site)
    trust = Registry(pins)
    start = login(site, keys, 0)
    results = {}
    for kind in ("omission", "fabrication"):
        conflict = kind == "omission"
        for size in range(6):
            for subset in combinations(range(5), size):
                for stage in STAGES:
                    original, sent = scenario(start, keys, pins, kind, subset, stage, prefix="Y")
                    with closing(sqlite3.connect(":memory:")) as db:
                        cp = checkpoint(original[2], keys, trust, db)
                    e, row, row_receipt = next(evaluate_rows(sent, trust))
                    row["receipt"] = row_receipt
                    pins[OP]["log_head"] = log.head(cp.entry)
                    index = log.check([cp], site, trust, pins[OP]["log_head"])
                    prior = log.assess(e, row, start, trust, index[e.id])
                    row["transparency"] = {
                        **prior,
                        "log": {"state": "verified", "complete_window": True},
                    }
                    score(results, "prior", conflict, prior["decision"])
                    for label, answers in [
                        ("adaptive", [conflict] * 3),
                        ("one_false", [not conflict, conflict, conflict]),
                        ("two_false", [not conflict, not conflict, conflict]),
                        ("all_false", [not conflict] * 3),
                        ("one_missing", [conflict, conflict, "?"]),
                        ("one_absent", [None, conflict, conflict]),
                    ]:
                        current, books, proofs = snapshot(keys, pins, [(e, answers, {})])
                        (item,) = rec.discover(site, books, {e.id: e}, index)
                        strict = rec.verify(
                            item,
                            books,
                            proofs.__getitem__,
                            current,
                            e,
                            row,
                            start,
                            cp,
                            unanimous=True,
                        )
                        score(
                            results,
                            "strict_" + label,
                            conflict,
                            strict["decision"],
                            strict["reads"],
                            len(strict["archive_recovered"]),
                        )
                        for budget in range(5) if label == "adaptive" else [3]:
                            policy = (
                                ("fixed" if budget == 4 else "adaptive" + str(budget))
                                if label == "adaptive"
                                else label
                            )
                            result = rec.verify(
                                item,
                                books,
                                proofs.__getitem__,
                                current,
                                e,
                                row,
                                start,
                                cp,
                                min(3, budget),
                                budget != 4,
                            )
                            score(
                                results,
                                policy,
                                conflict,
                                result["decision"],
                                result["reads"],
                                len(result["archive_recovered"]),
                            )
    return results


if __name__ == "__main__":
    report = study()
    data = json.dumps(report, indent=2)
    (ROOT / "docs/recovery-signed.json").write_text(data + "\n", encoding="utf8")
    print(data)
