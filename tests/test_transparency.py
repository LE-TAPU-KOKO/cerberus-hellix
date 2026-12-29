import json
import sqlite3
from datetime import timedelta

import pytest
from fastapi import HTTPException

from hellix import transparency as log
from hellix.api import investigate, transparency_demo
from hellix.ingest import parse
from hellix.trust import ROOT, Registry


@pytest.fixture
def sample():
    pins = json.loads((ROOT / "bench/transparency-collectors.json").read_text())
    chain = list(log.read(ROOT / "bench/transparency-log.jsonl"))
    site = chain[0].entry.service
    return pins, chain, site, pins["archive"]["log_head"]


def test_demo_keeps_payment_and_execution_separate():
    raw = transparency_demo().encode()
    r = investigate(raw, False, True)
    rows = [i for case in r["cases"] for i in case.get("intent", [])]
    assert r["transparency"][0]["missing_actions"] == 0
    assert len(rows) == 9
    assert all(row["receipt"]["state"] == "matched" for row in rows)
    assert rows[0]["lineage"]["decision"] == "supported"
    assert rows[0]["transparency"]["decision"] == "undecided"
    assert [r["transparency"]["loss"] for r in rows] == [
        "dissent missing",
        "registration gap",
        "complete",
        "substitution",
        "complete",
        "complete",
        "complete",
        "complete",
        "delivery gap",
    ]
    assert rows[4]["lineage"]["decision"] == "review"
    assert rows[4]["transparency"]["decision"] == "undecided"
    assert rows[5]["transparency"]["decision"] == "review"
    assert rows[7]["transparency"]["decision"] == "supported"
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"registry-A", b"registry-X"), False, True)


def test_missing_entire_payment_never_confers_support():
    data = transparency_demo().splitlines()
    r = investigate("\n".join(data[4:]).encode(), False, True)
    assert r["transparency"][0]["missing_actions"] == 1
    assert all(
        i["transparency"]["decision"] != "supported"
        for c in r["cases"]
        for i in c.get("intent", [])
    )


@pytest.mark.parametrize(
    "kind",
    [
        "suffix",
        "middle",
        "duplicate",
        "swap",
        "empty",
        "wrong-head",
        "no-head",
        "operator",
        "rewrite",
        "replay",
        "roster",
        "shared",
        "duplicate-witness",
        "two-witnesses",
        "bad-witness",
    ],
)
def test_malformed_or_unanchored_log(sample, kind):
    pins, chain, site, anchor = sample
    c = chain[0]
    if kind == "suffix":
        chain.pop()
    if kind == "middle":
        chain.pop(1)
    if kind == "duplicate":
        chain.insert(0, c)
    if kind == "swap":
        chain[:2] = reversed(chain[:2])
    if kind == "empty":
        chain = []
    if kind == "wrong-head":
        anchor = log.head(chain[1].entry)
    if kind == "no-head":
        anchor = None
    if kind == "operator":
        chain[0] = c.model_copy(update={"operator": chain[1].operator})
    if kind == "rewrite":
        chain[0] = c.model_copy(
            update={"entry": c.entry.model_copy(update={"reports": c.entry.reports[:-1]})}
        )
    if kind == "replay":
        site = "different"
    if kind == "roster":
        pins["registry-A"]["roots"] = ["new-origin"]
    if kind == "shared":
        pins["monitor-A"]["roots"] = ["origin-0"]
    if kind == "duplicate-witness":
        chain[0] = c.model_copy(update={"witnesses": (c.witnesses[0],) * 4})
    if kind == "two-witnesses":
        chain[0] = c.model_copy(update={"witnesses": c.witnesses[:2]})
    if kind == "bad-witness":
        chain[0] = c.model_copy(update={"witnesses": chain[1].witnesses})
    with pytest.raises(ValueError):
        log.check(chain, site, Registry(pins), anchor)


def test_quorum_and_publication(sample, tmp_path):
    pins, chain, site, anchor = sample
    path = tmp_path / "checkpoints.jsonl"
    trust = Registry(pins)
    for c in chain:
        head = log.publish(path, c.model_copy(update={"witnesses": c.witnesses[:3]}), trust)
    assert head == anchor and len(log.check(log.read(path), site, trust, head)) == 9
    with pytest.raises(ValueError):
        log.publish(path, chain[0], trust)
    assert len(list(log.read(path))) == 9
    path.write_text('{"entry":{},"entry":{}}')
    assert log.audit([], trust, site, path)[0]["state"] == "unverified log or head"


def test_other_verified_record_cannot_reuse_checkpoint(sample):
    from hellix.lineage import evaluate_rows

    pins, chain, _, _ = sample
    trust = Registry(pins)
    data = parse(transparency_demo())
    e, row, _ = next(evaluate_rows(data, trust))
    assert (
        log.assess(e, row, data[0], trust, chain[1])["reason"] == "authorization binding mismatch"
    )


def test_witness_durable_after_restart(tmp_path):
    pytest.importorskip("sklearn")
    from lab.transparency_signed import OP, PEERS, login, scenario, setup

    keys, pins = setup("field")
    trust = Registry(pins)
    start = login("field", keys)
    original, sent = scenario(start, keys, pins, "omission", (0, 1, 2), "delivery")
    a, b = [log.propose(batch[2], trust, batch[2].at, keys[OP].sign) for batch in [original, sent]]
    peer = PEERS[0]
    path = tmp_path / "monitor.sqlite"
    db = sqlite3.connect(path)
    seal = log.witness(a, trust, peer, keys[peer].sign, db)
    db.close()
    db = sqlite3.connect(path)
    try:
        assert log.witness(a, trust, peer, keys[peer].sign, db) == seal
        with pytest.raises(ValueError, match="history mismatch"):
            log.witness(b, trust, peer, keys[peer].sign, db)
        with pytest.raises(ValueError, match="late"):
            log.propose(original[2], trust, original[2].at + timedelta(seconds=61), keys[OP].sign)
    finally:
        db.close()


def test_field_report(sample, monkeypatch):
    pytest.importorskip("sklearn")
    from lab.transparency_signed import field

    pins, _, _, _ = sample
    data = parse(transparency_demo())
    monkeypatch.setattr(log, "location", lambda _: ROOT / "bench/transparency-log.jsonl")
    labels = {e.id: 0 for e in data if e.intent}
    with pytest.raises(ValueError):
        field(data, {}, Registry(pins))
    outcome = field(data, labels, Registry(pins))
    assert outcome["loss"]["dissent missing"] == 1
    assert outcome["window"]["state"] == "verified"


def test_public_inclusion_unbalanced_and_bounds():
    from lab.transparency_public import inclusion, leaf, pair

    a, b, c = map(leaf, (b"a", b"b", b"c"))
    root = pair(pair(a, b), c)
    assert inclusion(b"c", 2, 3, [pair(a, b)], root)
    assert inclusion(b"a", 0, 3, [b, c], root)
    assert not inclusion(b"a", 0, 3, [b], root)
    assert not inclusion(b"c", 2, 3, [pair(a, b), c], root)
    assert not inclusion(b"c", 3, 3, [pair(a, b)], root)
    assert not inclusion(b"other", 2, 3, [pair(a, b)], root)


def test_authenticated_replacement_of_another_action_invalidates_window(tmp_path):
    pytest.importorskip("sklearn")
    from hellix.collector import attest
    from lab.transparency_signed import OP, checkpoint, login, scenario, setup

    site = "field"
    keys, pins = setup(site)
    trust = Registry(pins)
    original, _ = scenario(login(site, keys), keys, pins, "omission", (0, 1, 2), "intact")
    event = original[2]
    db = sqlite3.connect(":memory:")
    cp = checkpoint(event, keys, trust, db)
    db.close()
    path = tmp_path / "log.jsonl"
    pins[OP]["log_head"] = log.publish(path, cp, trust)
    changed = attest(
        event.model_copy(update={"issuer": None, "signature": None, "detail": "corrected"}),
        event.issuer,
        keys[event.issuer].sign,
    )
    status, _ = log.audit([changed], Registry(pins), site, path)
    assert status["binding_mismatches"] == 1 and not status["complete_window"]
