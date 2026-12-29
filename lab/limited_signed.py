"""Signed closed-batch replay. The outcomes are generated in this simulator only."""

import json
from datetime import timedelta
from random import Random

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import batch
from hellix import recovery as rec
from hellix import resolution as res
from hellix import transparency as log
from hellix.coordination import PARTIES
from hellix.ingest import parse
from hellix.trust import ROOT, Registry
from lab.coordination_signed import link
from lab.limited_study import DRAWS, trial
from lab.recovery_signed import login, scenario, setup
from lab.resolution_signed import reviewer


def seal(cohort, keys, assessors, seed, truth):
    selected = batch.assignments(cohort, seed)
    labels = tuple(
        batch.Label(index=i, conflict=truth[i]) for i in selected.background + selected.targeted
    )
    drawn = cohort.window.locked + timedelta(minutes=1)
    book = batch.sign(
        batch.Batch(
            cohort=cohort, seed=seed, drawn=drawn, issued=drawn + timedelta(hours=5), labels=labels
        ),
        [k.sign for k in keys[:2]],
    )
    pin = batch.Pin(
        service=cohort.window.service,
        reviewers=assessors,
        head=batch.head(book),
        commitment=batch.digest("cohort", cohort),
        seed=seed,
        drawn=drawn,
    )
    return book, pin


def build(events, pairs, truth, trust, prior, budget=32):
    keys = [Ed25519PrivateKey.generate() for _ in range(4)]
    people = [reviewer(f"batch-{j}", k) for j, k in enumerate(keys)]
    w = batch.Window(
        service=prior.service,
        roster=log.roster(trust, prior.service),
        revision="sim-19",
        witnesses=tuple(people[2:]),
        opened=min(e.at for e in events),
        budget=budget,
        locked=max(e.at for e in events) + timedelta(minutes=2),
    )
    entries = []
    files = {}
    for event, pair in zip(events, pairs, strict=True):
        row = []
        for slot, v, key in zip(res.SLOTS, pair, keys[2:], strict=True):
            links = [link(k, k + "-unit") for k in PARTIES] + [link("org.supplier-unit", "parent")]
            if v > 0:
                links.append(link("org.callback-unit", "parent"))
            r = res.sign(
                res.Report(
                    service=w.service,
                    authorization=event.id,
                    scope=log.scope(event),
                    head=batch.digest("window", w),
                    slot=slot,
                    observed=event.at + timedelta(minutes=1),
                    score=abs(v),
                    complete=True,
                    links=tuple(links),
                ),
                key.sign,
            )
            row.append(r)
            files[event.id, slot] = r
        entries.append(batch.inspect_pair([k.public_key() for k in keys[2:]], w, event, row))
    cohort = batch.Cohort(window=w, entries=tuple(entries))
    book, pin = seal(cohort, keys, tuple(people[:2]), log.digest(["simulated-draw", 19]), truth)
    return batch.validate(book, pin, prior, trust), files


def demo():
    base = ROOT / "bench/recovery"
    trust = Registry(json.loads((ROOT / "bench/recovery-collectors.json").read_text()))
    prior = rec.load(base / "reviewers.json", res.Anchor, 16000)
    actual = [
        e
        for e in parse((ROOT / "bench/recovery.jsonl").read_text())
        if e.operation == "pay" and e.intent
    ]
    events = list(actual)
    truth = [int(e.transaction.split("-")[2]) in (0, 1, 3) for e in actual]
    # Background rows exercise the signed snapshot only. They are not delivered authorizations.
    for j in range(256):
        events.append(
            actual[0].model_copy(update={"id": f"demo-background-{j}", "transaction": f"sim-{j}"})
        )
        truth.append(bool(j % 2))
    pairs = [
        ((80 + i % 20, 97 - i % 17) if y else (-85 - i % 11, -93 + i % 9))
        for i, y in enumerate(truth)
    ]
    # Add disagreement to a subset of benign fixture cases without changing the alerts.
    for i in range(len(actual), len(events), 10):
        a, b = pairs[i]
        if a < 0:
            pairs[i] = (a, -b)
    panel, files = build(events, pairs, truth, trust, prior, budget=64)
    outputs = {"batch-pin": panel.pin, "batch": panel.book}
    for i, e in enumerate(actual):
        print(e.id, i in panel.held)
        for slot in res.SLOTS:
            outputs[f"{log.scope(e)}-batch-{slot}"] = files[e.id, slot]
    for k, obj in outputs.items():
        with (base / (k + ".json")).open("x", encoding="utf8") as f:
            f.write(obj.model_dump_json() + "\n")


def study():
    site = "limited.trial"
    keys, pins = setup(site)
    trust = Registry(pins)
    prior = res.Anchor(
        service=site,
        head="0" * 64,
        reviewers=tuple(
            reviewer("earlier-" + str(i), Ed25519PrivateKey.generate()) for i in range(2)
        ),
    )
    truth = [bool(i % 2) for i in range(256)]
    events = []
    for i, y in enumerate(truth):
        start = login(site, keys, i)
        _, sent = scenario(
            start, keys, pins, "omission" if y else "fabrication", (), "intact", prefix="Y"
        )
        e = sent[2]
        assert trust.verify(e) == "verified"
        events.append(e)
    regimes = {
        name: [] for name in ("natural", "copy", "disguised", "shared", "reverse", "constant")
    }
    for i, y in enumerate(truth):
        rng = Random(f"0.19/paired/{i}")
        a = (1 if y ^ (rng.random() < 0.04) else -1) * rng.randint(70, 100)
        b = (1 if y ^ (rng.random() < 0.07) else -1) * rng.randint(70, 100)
        regimes["natural"].append((a, b))
        regimes["copy"].append((a, a))
        regimes["disguised"].append((a, abs(b) if a > 0 else -abs(b)))
        regimes["shared"].append((-a, -b) if rng.random() < 0.2 else (a, b))
        regimes["reverse"].append((-a, -b))
        regimes["constant"].append((90, 90))
    results = {}
    for name, pairs in regimes.items():
        r = trial(pairs, truth, "simulated")
        for budget in (32, 64):
            panel, files = build(events, pairs, truth, trust, prior, budget)
            r[f"snapshot_{budget}"] = snapshot(panel, files, events, truth)
        results[name] = r
    return {"draws": DRAWS, "targets": results}


def snapshot(panel, files, events, truth):
    sample = {"reviews": 0, "wrong": 0, "reads": 0, "audit": panel.result}
    for i, e in enumerate(events):
        result = {"steps": []}
        decision, _ = batch.resolve(
            panel, e, lambda k, e=e, files=files: files[e.id, k], 2, result, rec.ERRORS
        )
        sample["reads"] += len(result["steps"])
        if decision == "review":
            assert i not in panel.held
            sample["reviews"] += 1
            sample["wrong"] += int(not truth[i])
    assert sample["reviews"] == (panel.result["remaining"] if panel.result["release"] else 0)
    return sample


if __name__ == "__main__":
    (ROOT / "docs/limited-signed.json").write_text(json.dumps(study(), indent=2) + "\n")
