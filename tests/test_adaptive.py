import asyncio
import base64
import json
from datetime import timedelta
from itertools import product

import httpx
import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import adaptive
from hellix import adjudication as audit
from hellix import recovery as rec
from hellix.api import app, investigate, recovery_demo
from hellix.ingest import parse
from hellix.recover import scan
from hellix.trust import ROOT, Registry

BASE = ROOT / "bench/recovery"
SITE = "harbor.demo"
RAW = recovery_demo().encode()
ROLES = rec.ROLES


@pytest.fixture
def inputs():
    return (
        rec.load(BASE / "audits.json", audit.Ledger, 4000000),
        rec.load(BASE / "reviewers.json", audit.Anchor, 16000),
        Registry(json.loads((ROOT / "bench/recovery-collectors.json").read_text())),
        parse(RAW.decode())[2],
    )


def test_verified_history_and_disjoint_keys(inputs):
    book, pin, trust, event = inputs
    history = audit.verify(*inputs, ROLES)
    assert history.source(ROLES[0]).positive == 24
    assert history.source(ROLES[0]).specificity < history.source(ROLES[1]).specificity
    first = pin.reviewers[0]
    for second in [
        first,
        pin.reviewers[1].model_copy(update={"roots": (first.domain,)}),
        pin.reviewers[1].model_copy(update={"domain": trust.pins[ROLES[0]][0].domain}),
    ]:
        with pytest.raises(ValueError, match="Shared"):
            audit.verify(
                book, pin.model_copy(update={"reviewers": (first, second)}), trust, event, ROLES
            )
    for changed in (
        {"service": "other"},
        {"records": book.records[:-1]},
        {"seals": book.seals[::-1]},
    ):
        with pytest.raises((ValueError, InvalidSignature)):
            audit.verify(book.model_copy(update=changed), pin, trust, event, ROLES)


@pytest.mark.parametrize(
    "fault", ["stale", "future", "duplicate", "unordered", "self", "delayed", "expired"]
)
def test_validly_signed_invalid_ledger(inputs, fault):
    book, pin, trust, event = inputs
    keys = [Ed25519PrivateKey.generate() for _ in range(2)]
    reviewers = tuple(
        r.model_copy(
            update={"public_key": base64.b64encode(k.public_key().public_bytes_raw()).decode()}
        )
        for k, r in zip(keys, pin.reviewers, strict=True)
    )
    records = list(book.records)
    issued = book.issued
    if fault == "duplicate":
        records.append(records[-1])
    elif fault == "stale":
        issued = event.at - timedelta(days=31)
    elif fault == "future":
        issued = event.at
    elif fault == "unordered":
        records.reverse()
    elif fault == "delayed":
        records[-1] = records[-1].model_copy(update={"resolved": event.at})
    elif fault == "self":
        records[-1] = records[-1].model_copy(update={"authorization": event.id})
    else:
        records = [
            r.model_copy(
                update={
                    "observed": r.observed - timedelta(days=92),
                    "resolved": r.resolved - timedelta(days=92),
                }
            )
            for r in records
        ]
    signed = audit.sign(
        book.model_copy(update={"issued": issued, "records": tuple(records), "seals": ()}),
        [k.sign for k in keys],
    )
    pin = pin.model_copy(update={"reviewers": reviewers, "head": audit.commitment(signed)})
    if fault == "expired":
        assert audit.verify(signed, pin, trust, event, ROLES).source(ROLES[1]).positive == 0
    else:
        with pytest.raises(ValueError):
            audit.verify(signed, pin, trust, event, ROLES)


def test_suspension_recovers_and_is_class_conditional():
    h = adaptive.History()
    for _ in range(3):
        h.update(ROLES, (False, True, True), True)
    for _ in range(80):
        h.update(ROLES, (False, False, False), False)
    assert h.source(ROLES[0]).suspended
    assert h.source(ROLES[0]).negative == 32
    read = []
    result = adaptive.run(tuple(map(h.source, ROLES)), lambda i: read.append(i) or 1)
    assert set(read) == {1, 2} and result["decision"] == "review"
    for _ in range(2):
        h.update(ROLES, (True, True, True), True)
    assert not h.source(ROLES[0]).suspended
    with pytest.raises(ValueError):
        h.update(("x", "x", "y"), (True, True, True), True)


def test_cost_and_budget_invariants(inputs):
    history = audit.verify(*inputs, ROLES)
    sources = tuple(map(history.source, ROLES))
    for reports, budget, profile, allow in product(
        product((0, 1, 2), repeat=3), range(4), adaptive.COSTS, (False, True)
    ):
        seen = []
        result = adaptive.run(
            sources,
            lambda i, seen=seen, reports=reports: seen.append(i) or reports[i],
            profile,
            budget,
            allow,
        )
        assert len(seen) == len(set(seen)) <= budget
        assert result["read_cost"] == pytest.approx(
            sum(adaptive.COSTS[profile].reads[i] for i in seen)
        )
        assert result["decision"] != "supported" or (allow and reports == (0, 0, 0))
        assert result["decision"] != "review" or reports == (1, 1, 1)
        if profile == "expensive" or budget < 3:
            assert not seen
    low, high = adaptive.run(sources, lambda _: 1)["range"]
    assert 0 < low < high < 1


def test_joint_policy_requires_matching_panel_and_recent_confirmations():
    h = adaptive.History()
    reports = (True, True, False)
    for _ in range(12):
        h.update(ROLES, reports, True)
    assert adaptive.patterns(h, ROLES[::-1]) is None

    def decide():
        return adaptive.run(
            tuple(map(h.source, ROLES)), reports.__getitem__, groups=adaptive.patterns(h, ROLES)
        )

    assert decide()["decision"] == "review"
    h.update(ROLES, reports, False)
    assert decide()["decision"] == "undecided"


def test_field_failure_is_closed_and_independent_of_upload(inputs, tmp_path):
    _, _, trust, _ = inputs
    for path in BASE.glob("*Index.json"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    report, _ = scan(
        SITE,
        trust,
        RAW,
        "Y-A-Y-0-1",
        3,
        base=tmp_path,
        archive=ROOT / "bench/recovery-log.jsonl",
        strategy="balanced",
    )
    assert report["check"]["reads"] == 0
    assert report["check"]["reason"] == "independent audit ledger unverified"
    assert report["check"]["decision"] == "undecided"


def test_adaptive_api_and_field_agree(inputs):
    _, _, trust, _ = inputs
    for i, expected in [(0, "review"), (2, "supported"), (3, "undecided"), (6, "undecided")]:
        target = f"Y-A-Y-{i}-1"
        cli, _ = scan(
            SITE,
            trust,
            RAW,
            target,
            3,
            base=BASE,
            archive=ROOT / "bench/recovery-log.jsonl",
            strategy="balanced",
        )
        ui = investigate(RAW, False, True, target=(SITE, target), reads=3, strategy="balanced")[
            "recovery"
        ][0]
        assert ui["check"] == cli["check"] and ui["check"]["decision"] == expected
        if i == 6:
            assert ui["check"]["original"] and not ui["check"]["audit_head"]
        else:
            assert ui["check"]["audit_head"]


def test_reject_unrecognized_strategy():
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as client:
            return await client.post(
                "/api/investigate?sample=true&lookup_service=harbor.demo&lookup_action=Y-A-Y-1-1&strategy=unknown",
                content=RAW,
            )

    assert asyncio.run(send()).status_code == 422


def test_replay_accounting_and_policy_stress():
    from lab.adaptive_public import replay

    stream = [(ROLES, (True, True, False), False)] * 32
    rows = replay(stream, False)
    assert rows["majority"]["false_review"] == 32
    assert rows["sparse"]["undecided"] == 32
    assert rows["sparse"]["reads"] < rows["cold"]["reads"]
    assert rows["sparse"]["loss"] > rows["defer"]["loss"]
    assert all(
        r["correct"] + r["wrong_support"] + r["false_review"] + r["undecided"] == 32
        for r in rows.values()
    )


def test_identical_history_cannot_learn_from_current_ground_truth():
    from lab.adaptive_public import replay

    a = [(ROLES, (True, True, True), True)] * 4
    b = [(ROLES, (True, True, True), False)] * 4
    left, right = replay(a, False), replay(b, False)
    for k in left:
        assert left[k]["reads"] == right[k]["reads"]
        assert left[k]["correct"] == right[k]["false_review"]
