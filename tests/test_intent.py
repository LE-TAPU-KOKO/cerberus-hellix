from datetime import timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from hellix.api import intent_demo, investigate
from hellix.collector import attest
from hellix.ingest import parse
from hellix.intent import audit, replay, screen
from hellix.schema import Event, Terms
from hellix.trust import Registry


def test_action_sample_isolated():
    raw = intent_demo().encode()
    cases = investigate(raw, False, True)["cases"]
    assert all(c["verdict"] == "Inconclusive" for c in cases)
    rows = {r["sequence"]: r for case in cases for r in case.get("intent", [])}
    assert [rows[i]["decision"] for i in range(1, 8)] == [
        "supported",
        "review",
        "supported",
        "review",
        "review",
        "undecided",
        "review",
    ]
    assert rows[2]["consent_delta"] == ["recipient"]
    assert rows[2]["receipt"]["state"] == "matched"
    assert rows[3]["receipt"]["fields"] == ["recipient"]
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"team-9", b"team-4"), False, True)
    assert all(
        row["decision"] == "undecided" for _, row, _ in audit(parse(raw.decode()), Registry({}))
    )


@pytest.fixture
def sample():
    pytest.importorskip("sklearn")
    from lab.intent_signed import action, login, setup

    keys, pins = setup("lab")
    start = login("lab", keys, 1)

    def make(pos=1, scenario="ordinary", **kw):
        return action(start, keys, pos, scenario, **kw)

    def sign(event, **kw):
        return attest(
            event.model_copy(update=dict(kw, signature=None, issuer=None)),
            event.issuer,
            keys[event.issuer].sign,
        )

    return start, make, sign, pins


@pytest.mark.parametrize(
    "kind,reason",
    [
        ("ordinary", "all checks agree"),
        ("recipient", "confirmed terms differ"),
        ("quantity", "confirmed terms differ"),
        ("purpose", "confirmed terms differ"),
        ("declined", "explicitly declined"),
        ("scope", "outside action scope"),
        ("large", "outside action scope"),
        ("denied", "policy denies action"),
        ("changed", "session invalidated"),
        ("revoked", "session invalidated"),
    ],
)
def test_action_checks(sample, kind, reason):
    start, make, _, pins = sample
    records = [start, *make(scenario=kind)]
    _e, row = next(replay(records, Registry(pins)))
    assert screen(row, "contact")["decision"] == "supported"
    assert screen(row)["reason"] == reason
    assert screen(row)["decision"] == ("supported" if kind == "ordinary" else "review")


@pytest.mark.parametrize("gap", ["signal", "consent", "permission", "sequence"])
def test_missing_evidence_and_future_signal(sample, gap):
    start, make, _, pins = sample
    view = list(audit([*make(2), start, *make(gap=gap)], Registry(pins)))
    assert view[0][1]["decision"] == "undecided"
    assert view[0][1]["first"] and not view[1][1]["first"]


def test_forged_claim_and_transplant(sample):
    start, make, sign, pins = sample
    pulse, request, _ = make()
    other = make(2)[1]
    for claim in (
        request.intent.consent.model_copy(update={"approval": "edited"}),
        other.intent.consent,
    ):
        altered = sign(request, intent=request.intent.model_copy(update={"consent": claim}))
        assert (
            next(audit([start, pulse, altered], Registry(pins)))[1]["reason"]
            == "confirmation invalid signature"
        )
    bad = request.model_copy(update={"trace": "edited"})
    assert next(audit([start, pulse, bad], Registry(pins)))[1]["decision"] == "undecided"


@pytest.mark.parametrize("role", ["Permission", "Confirmation", "Continuity", "Audit"])
def test_separate_authorities(sample, role):
    start, make, _, pins = sample
    pins["FC-" + role]["domain"] = pins["FC-Authorization"]["domain"]
    _, decision, receipt = next(audit([start, *make()], Registry(pins)))
    if role == "Audit":
        assert receipt["state"] == "unverified"
    else:
        assert decision["decision"] == "undecided"


def test_receipt_never_changes_authorization(sample):
    start, make, sign, pins = sample
    p, a, r = make(changed=True)
    before = None
    for more, state in [
        ([], "missing"),
        ([r], "changed"),
        ([sign(r, at=a.at)], "unverified"),
        ([sign(r, trace="other")], "unverified"),
        ([r, sign(r, id="other")], "ambiguous"),
    ]:
        _, row, receipt = next(audit([start, p, a, *more], Registry(pins)))
        assert receipt["state"] == state and row["decision"] == "supported"
        if before:
            assert before == row
        before = row


def test_session_sequence_bindings_and_totals(sample):
    start, make, sign, pins = sample
    p, a, _ = make(scenario="split")
    second = make(2, "split")

    def last(*records):
        return list(audit([start, *records], Registry(pins)))[-1][1]

    assert last(p, *second)["reason"] == "action history gap"
    assert last(a, *second)["reason"] == "signal sequence gap"
    assert last(p, a, *second)["reason"] == "session limit exceeded"
    assert last(p, sign(a, kind="deny"), *second)["spent"] == 0
    assert last(p, a, *make(2, "reuse"))["reason"] == "approval reused"
    assert last(*make(scenario="revoked"), *make(2))["reason"] == "session invalidated"
    assert last(sign(p, trace="other"), a)["reason"] == "checkpoint mismatch"
    assert last(sign(p, at=a.at), a)["decision"] == "undecided"
    assert last(p, sign(a, at=start.at + timedelta(minutes=10)))["decision"] == "undecided"
    with pytest.raises(ValueError, match="Duplicate"):
        last(p, a, a)


def test_no_ambiguous_or_expired_authorizations(sample):
    start, make, sign, pins = sample

    def expired(e, c, g):
        return e, c.model_copy(update={"expires": e.at}), g

    assert (
        next(audit([start, *make(mutate=expired)], Registry(pins)))[1]["reason"]
        == "confirmation outside validity window"
    )
    p, a, _ = make()
    other = sign(a, id="other", intent=a.intent.model_copy(update={"consent": None}))
    for ordered in ([a, other], [other, a]):
        assert all(
            row["decision"] == "undecided"
            for _, row, _ in audit([start, p, *ordered], Registry(pins))
        )


@pytest.mark.parametrize("value", [True, 0, -1, 2.0, 2**53, "7"])
def test_strict_quantities(value):
    q = next(e for e in parse(intent_demo()) if e.intent)
    with pytest.raises(ValidationError):
        Terms.model_validate({**q.intent.requested.model_dump(), "quantity": value})
    with pytest.raises(ValidationError):
        Event.model_validate({**q.model_dump(), "kind": "effect"})


def test_field_labels_and_leakage(sample):
    from lab.intent_signed import evaluate

    start, make, _, pins = sample
    events = [start, *make(), *make(2, "recipient")]
    ids = [e.id for e in events if e.intent]
    for bad in ({}, {ids[0]: 0}, {ids[0]: True, ids[1]: 1}):
        with pytest.raises(ValueError, match="binary"):
            evaluate(events, Registry(pins), bad)
    a, b = [evaluate(events, Registry(pins), {ids[0]: v, ids[1]: 1 - v}) for v in (0, 1)]
    assert a["all"]["continuous"]["reasons"] == b["all"]["continuous"]["reasons"]
    assert a["all"]["continuous"]["tp"] == 1 and b["all"]["continuous"]["tp"] == 0
    assert a["first"]["continuous"]["n"] == 1


def test_external_money_and_nonanticipation():
    pytest.importorskip("sklearn")
    from lab.intent_public import CLEAR, CREATED, GOODS, INVOICE, cents, classify

    assert cents("99.29") == 9929
    with pytest.raises(ValueError):
        cents("0.009")

    def row(kind, day, value="1"):
        return {
            "concept:name": kind,
            "time:timestamp": f"2024-04-0{day}T00:00:00Z",
            "Cumulative net worth (EUR)": value,
        }

    base = [row(CREATED, 1), row(GOODS, 2), row(CLEAR, 4)]
    assert classify([*base, row(INVOICE, 5)]) == "missing"
    assert classify([*base, row(INVOICE, 4)]) == "ambiguous"
    assert classify([*base, row(INVOICE, 3, "2")]) == "value_change"
    assert classify([*base, row(INVOICE, 3), row("Change Price", 5)]) == "match"
    assert classify([*base, row(INVOICE, 3), row("Change Price", 3)]) == "ambiguous"
