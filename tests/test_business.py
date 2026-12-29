import json
from datetime import timedelta

import pytest
from fastapi import HTTPException

from hellix.api import business_demo, intent_demo, investigate
from hellix.business import evaluate_rows
from hellix.collector import attest, sign_mandate
from hellix.ingest import parse
from hellix.trust import Registry


def test_isolated_examples_and_unchanged_actions():
    raw = business_demo().encode()
    cases = investigate(raw, False, True)["cases"]
    checks = [r for c in cases for r in c.get("intent", [])]
    assert all(c["verdict"] == "Inconclusive" for c in cases)
    assert all(r["decision"] == "supported" and r["receipt"]["state"] == "matched" for r in checks)
    assert [r["business"]["decision"] for r in checks] == [
        "review",
        "supported",
        "review",
        "review",
        "undecided",
        "supported",
        "undecided",
        "review",
    ]
    assert checks[0]["business"]["delta"] == ["recipient"]
    assert checks[0]["business"]["owner"] == "different holder"
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"supplier-8", b"supplier-9"), False, True)
    assert all(
        row["business"]["decision"] == "undecided"
        for _, row, _ in evaluate_rows(parse(raw.decode()), Registry({}))
    )
    legacy = investigate(intent_demo().encode(), False, True)["cases"]
    assert all(
        r["business"]["decision"] == "undecided"
        for case in legacy
        for r in case.get("intent", [])
        if r["decision"] == "supported"
    )


@pytest.fixture
def environment():
    pytest.importorskip("sklearn")
    from lab.business_signed import authorities, login, payment

    keys, pins = authorities("factory")
    start = login("factory", keys, 33)

    def make(pos=1, case="ordinary", **kwargs):
        return payment(start, keys, pos, case, **kwargs)

    def result(*records):
        return list(evaluate_rows([start, *records], Registry(pins)))[-1][1]

    def resign(e, b):
        unsigned = e.model_copy(
            update={
                "issuer": None,
                "signature": None,
                "intent": e.intent.model_copy(update={"business": b}),
            }
        )
        return attest(unsigned, e.issuer, keys[e.issuer].sign)

    return make, result, resign, pins, start


@pytest.mark.parametrize(
    "case,outcome",
    [
        ("ordinary", "supported"),
        ("amended", "supported"),
        ("superseded", "undecided"),
        ("late", "undecided"),
        ("owner", "review"),
        ("supplier", "review"),
        ("consumed", "review"),
        ("withdrawn", "review"),
        ("amount", "review"),
        ("redirect", "review"),
        ("both", "review"),
    ],
)
def test_action_agrees_while_business_context_changes(environment, case, outcome):
    make, result, *_ = environment
    p, a, r = make(case=case)
    before = result(p, a)
    after = result(r, a, p)
    assert before == after
    assert before["decision"] == "supported"
    assert before["business"]["decision"] == outcome
    assert before["business"]["possible_misled"] == (outcome == "review")


@pytest.mark.parametrize("gap", ["status", "owner", "mandate", "close", "unavailable"])
def test_unverified_claims_defer_but_independent_conflicts_survive(environment, gap):
    make, result, *_ = environment
    assert result(*make(gap=gap))["business"]["decision"] == "undecided"
    assert result(*make(case="both", gap=gap))["business"]["decision"] == "review"


@pytest.mark.parametrize(
    "role,shared", [("Payee", "Authorization"), ("Mandates", "Confirmation"), ("Payee", "Mandates")]
)
def test_shared_authorities(environment, role, shared):
    make, result, _, pins, _ = environment
    pins["FC-" + role]["domain"] = pins["FC-" + shared]["domain"]
    assert result(*make())["business"]["decision"] == "undecided"


def test_order_replay_including_multiple_sessions(environment):
    make, result, _, pins, start = environment
    from lab.business_signed import authorities, login, payment

    assert (
        result(*make(order="po1"), *make(2, order="po1"))["business"]["reason"] == "mandate reused"
    )
    keys, pins = authorities("factory")
    records = []
    for i in [1, 2]:
        start = login("factory", keys, i)
        records.extend([start, *payment(start, keys, 1, order="same")])
    checks = [row["business"]["decision"] for _, row, _ in evaluate_rows(records, Registry(pins))]
    assert checks == ["supported", "review"]


def test_outer_signature_does_not_replace_business_signatures(environment):
    make, result, resign, _, _ = environment
    p, a, _ = make()
    other = make(2)[1].intent.business
    b = a.intent.business
    with pytest.raises(ValueError):
        sign_mandate(b.mandate, lambda _: b"")
    for update in (
        {"supplier": "alternate"},
        {"order": "different"},
        {"ownership": other.ownership},
        {"status": other.status},
        {"mandate": b.mandate.model_copy(update={"revision": 8})},
    ):
        row = result(p, resign(a, b.model_copy(update=update)))
        assert row["business"]["decision"] == "undecided"


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("outcome", "no_match", "recipient no_match"),
        ("outcome", "closed", "recipient closed"),
        ("holder", None, "owner unresolved"),
        ("account", "other", "owner wrong account"),
    ],
)
def test_recipient_outcomes(environment, field, value, reason):
    make, result, *_ = environment

    def alter(m, s, o):
        return m, s, o.model_copy(update={field: value})

    assert result(*make(alter=alter))["business"]["reason"] == reason


def test_revision_and_observation_window(environment):
    make, result, *_ = environment

    def alter(m, s, o):
        return (
            m,
            s.model_copy(update={"digest": "0" * 64}),
            o.model_copy(update={"observed": o.observed - timedelta(seconds=2)}),
        )

    check = result(*make(alter=alter))["business"]
    assert (check["decision"], check["owner"], check["mandate"]) == (
        "undecided",
        "stale",
        "unlinked status",
    )


def test_field_invariance_and_label_contract(environment, tmp_path, monkeypatch):
    from hellix import trust
    from lab.business_signed import evaluate

    make, _, _, pins, start = environment
    records = [start, *make(), *make(2, "redirect")]
    (tmp_path / ".hellix").mkdir()
    (tmp_path / ".hellix/collectors.json").write_text(json.dumps(pins))
    monkeypatch.setattr(trust, "ROOT", tmp_path)
    raw = "\n".join(e.model_dump_json(exclude_none=True) for e in records)
    assert len(investigate(raw.encode(), False)["cases"]) == 3
    auth = trust.registry()
    a, b = [e.id for e in records if e.intent]
    first = evaluate(records, auth, {a: 0, b: 1})
    swapped = evaluate(records, auth, {a: 1, b: 0})
    assert first["all"]["combined"]["tp"] == 1
    assert swapped["all"]["combined"]["tp"] == 0
    assert first["all"]["combined"]["reasons"] == swapped["all"]["combined"]["reasons"]
    for bad in ({a: True, b: 0}, {a: 0}, {a: 1, b: 1, "other": 1}):
        with pytest.raises(ValueError):
            evaluate(records, auth, bad)
    with pytest.raises(ValueError):
        evaluate(records, Registry({}), {a: 1, b: 0})


def test_public_diagnostics():
    from lab.business_psr import rates
    from lab.business_public import compare

    p = compare(
        [("a", "One Inc."), ("a", "Two"), ("b", "ONE INC"), ("c", "ABC")],
        [("a", "Two"), ("b", "One-Inc"), ("c", "abcde"), ("d", "missing")],
    )
    assert p["ambiguous"] == p["missing"] == p["formatting"] == p["different"] == 1
    assert p["names_on_multiple_keys"] == 1
    assert rates([(1, 2), (None, 100)])["carry_error"] == 1
