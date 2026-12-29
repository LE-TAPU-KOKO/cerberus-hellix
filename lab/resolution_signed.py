"""Matched payment replays with two additional, noisy reserve channels."""

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import combinations
from random import Random

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import recovery as rec
from hellix import resolution as res
from hellix import transparency as log
from hellix.adaptive import History
from hellix.adjudication import Anchor, Reviewer
from hellix.calibration import Monitor
from hellix.coordination import PARTIES
from hellix.ingest import parse
from hellix.lineage import evaluate_rows
from hellix.trust import ROOT, Registry
from lab.adaptive_public import order, score
from lab.adaptive_signed import FAULTS, reports
from lab.coordination_signed import link
from lab.recovery_signed import STAGES, b64, checkpoint, login, scenario, setup, snapshot

START = datetime(2026, 12, 1, tzinfo=UTC)


def reviewer(name, key):
    return Reviewer(domain=name, public_key=b64(key.public_key().public_bytes_raw()))


def noise(truth, index, phase):
    u = Random(f"hellix-18/{phase}/{index}")
    return tuple(truth ^ (u.random() < rate) for rate in (0.04, 0.07))


def panel(site, trust, prior):
    keys = [Ed25519PrivateKey.generate() for _ in range(4)]
    people = [reviewer(f"reserve-{i}", k) for i, k in enumerate(keys)]
    records = []
    for i in range(512):
        truth = bool(i % 2)
        a, b = noise(truth, i, "calibration")
        records.append(
            res.Outcome(
                authorization=f"prior-{i}",
                scope=log.digest(["prior", i]),
                resolved=START - timedelta(hours=514 - i),
                agreed=a if a == b else None,
                score=90,
                conflict=truth,
            )
        )
    book = res.sign_book(
        res.Book(
            service=site,
            issued=START - timedelta(hours=1),
            roster=log.roster(trust, site),
            revision="sim-v1",
            witnesses=tuple(people[2:]),
            records=tuple(records),
        ),
        [k.sign for k in keys[:2]],
    )
    pin = Anchor(service=site, head=res.head(book), reviewers=tuple(people[:2]))
    return res.validate(book, pin, prior, trust), keys[2:]


def proof(event, panel, keys, answers):
    evidence = {}
    for slot, key, conflict in zip(res.SLOTS, keys, answers, strict=True):
        links = [link(k, k + "-unit") for k in PARTIES] + [link("org.supplier-unit", "parent")]
        if conflict:
            links.append(link("org.callback-unit", "parent"))
        evidence[slot] = res.sign(
            res.Report(
                service=event.service,
                authorization=event.id,
                scope=log.scope(event),
                head=panel.pin.head,
                slot=slot,
                observed=event.at + timedelta(minutes=1),
                score=90,
                complete=True,
                links=tuple(links),
            ),
            key.sign,
        )
    return evidence


def demo():
    base = ROOT / "bench/recovery"
    trust = Registry(json.loads((ROOT / "bench/recovery-collectors.json").read_text()))
    prior = rec.load(base / "reviewers.json", Anchor, 16000)
    p, keys = panel(prior.service, trust, prior)
    files = {"reserve-pin": p.pin, "reserve": p.book}
    for e in parse((ROOT / "bench/recovery.jsonl").read_text()):
        if e.operation != "pay":
            continue
        i = int(e.transaction.split("-")[2])
        answers = (True, False) if i == 8 else (i in (0, 1, 3),) * 2
        for name, obj in proof(e, p, keys, answers).items():
            files[log.scope(e) + "-" + name] = obj
    for stem, obj in files.items():
        with (base / (stem + ".json")).open("x", encoding="utf8") as f:
            f.write(obj.model_dump_json() + "\n")


def study():
    site = "resolution.trial"
    keys, pins = setup(site)
    trust = Registry(pins)
    prior = Anchor(
        service=site,
        head="0" * 64,
        reviewers=tuple(
            reviewer("oversight-" + str(i), Ed25519PrivateKey.generate()) for i in range(2)
        ),
    )
    p, witnesses = panel(site, trust, prior)
    grid = sorted(
        (
            (k, c, s)
            for k in ("omission", "fabrication")
            for n in range(6)
            for c in combinations(range(5), n)
            for s in STAGES
        ),
        key=order,
    )
    watches = {}
    delayed = []
    histories = {k: History() for k in FAULTS}
    rows = {k: {} for k in FAULTS}
    for i, (kind, subset, stage) in enumerate(grid):
        y = kind == "omission"
        start = login(site, keys, i)
        original, sent = scenario(start, keys, pins, kind, subset, stage, prefix="Y")
        with closing(sqlite3.connect(":memory:")) as db:
            cp = checkpoint(original[2], keys, trust, db)
        e, row, receipt = next(evaluate_rows(sent, trust))
        row["receipt"] = receipt
        index = log.check([cp], site, trust, log.head(cp.entry))
        row["transparency"] = {
            **log.assess(e, row, start, trust, cp),
            "log": {"state": "verified", "complete_window": True},
        }
        first, second = noise(y, i, "test")
        variants = {
            "reserve": (first, second),
            "one_reversed": (not first, second),
            "both_reversed": (not first, not second),
            "selective_loss": (first, second),
            "switch": (first, second) if i < 128 else (not first, not second),
        }
        objects = {k: proof(e, p, witnesses, v) for k, v in variants.items()}
        if y:
            objects["selective_loss"].pop(res.SLOTS[1])
        if i >= 4 and i % 4 == 0:
            for label, record in delayed[i - 4].items():
                watches[label].update(*record)
        delayed.append(
            {
                label: (a if a == b else None, 90, y)
                for label, (a, b) in variants.items()
                if label != "selective_loss" or not y
            }
        )
        for label in variants:
            watches.setdefault(label, Monitor(p.profile))
        cache = {}
        for fault in FAULTS:
            answers = reports(fault, i, y)
            if answers not in cache:
                current, books, obs = snapshot(keys, pins, [(e, answers, {})])
                (item,) = rec.discover(site, books, {e.id: e}, index)
                cache[answers] = (item, books, obs.__getitem__, current, e, row, start, cp)
            args = cache[answers]
            h = histories[fault]
            if i >= 4 and i % 4 == 0:
                prev = grid[i - 4][0] == "omission"
                h.update(
                    rec.ROLES,
                    reports(fault, i - 4, prev),
                    not prev if fault == "bad_audit" else prev,
                )
            base = rec.verify(*args, strategy="balanced", history=h)
            counts = rows[fault]
            score(
                counts, "prior", y, base["decision"], base["reads"], base["assessment"]["read_cost"]
            )
            for variant, proofs in objects.items():

                def fetch(name, proofs=proofs):
                    if name not in proofs:
                        raise FileNotFoundError
                    return proofs[name]

                monitored = replace(p, monitor=watches[variant])
                for label, panel_state in (
                    (variant, p),
                    ("guard_" + variant, monitored),
                    ("recheck_" + variant, monitored),
                ):
                    follow = label.startswith("recheck_")
                    check = rec.verify(
                        *args,
                        strategy="recheck" if follow else "reserve",
                        history=h,
                        reserve=panel_state,
                        reserve_fetch=fetch,
                    )
                    d = check["decision"]
                    cost = 0.1 * check["reads"]
                    if follow:
                        assert check["reads"] <= 3 and (
                            d == base["decision"]
                            or (base["decision"] == "undecided" and d == "review")
                        )
                        cost += base["assessment"]["read_cost"] - 0.1 * base["reads"]
                    score(counts, label, y, d, check["reads"], cost)
                    r = counts[label]
                    r.setdefault("recovered_correct", 0)
                    r.setdefault("recovered_wrong", 0)
                    if base["decision"] == "undecided" and d != "undecided":
                        r[
                            "recovered_correct"
                            if d == ("review" if y else "supported")
                            else "recovered_wrong"
                        ] += 1
    reference = json.loads((ROOT / "docs/adaptive-signed.json").read_text())
    for fault in FAULTS:
        for metric in ("correct", "false_review", "wrong_support", "undecided", "reads"):
            if rows[fault]["prior"][metric] != reference[fault]["all"]["sparse"][metric]:
                raise ValueError("0.17 baseline drift")
    return {
        "profile": p.profile,
        "scenarios": rows,
        "alarms": {name: m.state for name, m in watches.items()},
    }


if __name__ == "__main__":
    data = study()
    print(data["scenarios"]["two"])
    (ROOT / "docs/resolution-signed.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )
