import json
from datetime import timedelta

import pytest
from fastapi import HTTPException

from hellix.api import investigate, legitimacy_demo
from hellix.collector import attest
from hellix.deception import caution, cues
from hellix.ingest import parse
from hellix.legitimacy import evaluate_rows
from hellix.trust import Registry


def test_isolated_legitimacy_samples():
    raw = legitimacy_demo().encode()
    cases = investigate(raw, False, True)["cases"]
    rows = [r for case in cases for r in case.get("intent", [])]
    assert all(
        r["business"]["decision"] == "supported" and r["receipt"]["state"] == "matched"
        for r in rows
    )
    assert all(c["verdict"] == "Inconclusive" for c in cases)
    assert [r["legitimacy"]["decision"] for r in rows] == [
        "review",
        "supported",
        "review",
        "review",
        "undecided",
        "undecided",
        "review",
        "undecided",
    ]
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"purchasing", b"edited"), False, True)
    assert all(
        r["legitimacy"]["decision"] == "undecided"
        for _, r, _ in evaluate_rows(parse(raw.decode()), Registry({}))
    )


@pytest.fixture
def site():
    pytest.importorskip("sklearn")
    from lab.legitimacy_signed import authorities, login, purchase

    keys, pins = authorities("warehouse")
    start = login("warehouse", keys, 8)

    def make(pos=1, case="clean", **kwargs):
        return purchase(start, keys, pos, case, **kwargs)

    def last(*events):
        return list(evaluate_rows([start, *events], Registry(pins)))[-1][1]["legitimacy"]

    def resign(a, **claims):
        b = a.intent.business
        changed = b.model_copy(update={"evidence": b.evidence.model_copy(update=claims)})
        e = a.model_copy(
            update={
                "issuer": None,
                "signature": None,
                "intent": a.intent.model_copy(update={"business": changed}),
            }
        )
        return attest(e, a.issuer, keys[a.issuer].sign)

    return make, last, resign, pins, start


@pytest.mark.parametrize(
    "kind,reason",
    [
        ("denied", "known contact denied payment"),
        ("amount", "requisition scope mismatch"),
        ("cancelled", "requisition cancelled"),
        ("suspended", "supplier suspended"),
        ("clean", "independent evidence agrees"),
    ],
)
def test_conflicts_and_receipt_isolation(site, kind, reason):
    make, last, *_ = site
    p, a, r = make(case=kind)
    v = last(p, a)
    assert v["reason"] == reason and v == last(r, a, p)
    assert v["possible_deception"] == (kind != "clean")


@pytest.mark.parametrize("key", ["demand", "standing", "callback"])
def test_partial_coverage(site, key):
    make, last, *_ = site
    assert last(*make(missing=key))["decision"] == "undecided"
    assert last(*make(case="multiple", missing=key))["decision"] == "review"


@pytest.mark.parametrize("key", ["demand", "standing", "callback", "communication"])
def test_independent_authorities_and_transplants(site, key):
    make, last, resign, pins, _ = site
    p, a, _ = make()
    other = make(2)[1].intent.business.evidence
    edited = resign(a, **{key: getattr(other, key)})
    assert last(p, edited)["checks"][key] == "invalid signature"
    assert last(p, edited)["decision"] == "undecided"
    pins["FC-" + key.title()]["domain"] = pins["FC-Mandates"]["domain"]
    assert last(p, a)["decision"] == "undecided"


@pytest.mark.parametrize(
    "name,change,expected",
    [
        ("standing", {"supplier": "other"}, "wrong supplier"),
        ("callback", {"digest": "f" * 64}, "wrong mandate"),
        ("demand", {"actor": "operator-8"}, "dependent origin"),
        ("callback", {"actor": "purchasing"}, "shared evidence"),
        ("standing", {"roots": ("records", "inventory")}, "shared evidence"),
        ("callback", {"result": "unreachable"}, "unreachable"),
    ],
)
def test_unreliable_sources(site, name, change, expected):
    make, last, *_ = site

    def alter(statements):
        statements[name] = statements[name].model_copy(update=change)

    v = last(*make(alter=alter))
    assert v["decision"] == "undecided" and v["checks"][name] == expected


@pytest.mark.parametrize(
    "role,date", [("demand", "recorded"), ("standing", "enrolled"), ("callback", "established")]
)
def test_prior_records_and_fresh_observation(site, role, date):
    make, last, _, _, start = site

    def late(statements):
        statements[role] = statements[role].model_copy(update={date: start.at})

    assert last(*make(alter=late))["checks"][role] == "established too late"

    def stale(statements):
        statements[role] = statements[role].model_copy(
            update={"observed": start.at + timedelta(seconds=4)}
        )

    assert last(*make(alter=stale))["checks"][role] == "stale"


def test_reuse_with_tainted_prior_context(site):
    make, last, *_ = site
    first = make(shared=True, req="item")
    assert last(*first)["overlap"] == [["demand", "callback"]]
    assert last(*make(case="suspended", shared=True))["decision"] == "review"
    assert last(*first, *make(2, req="item"))["reason"] == "requisition reused"


def test_language_never_establishes_fraud(site):
    make, last, *_ = site
    assert not caution(cues("URGENT! urgent"))
    assert caution(cues("URGENT. Do not call."))
    result = last(*make(pressure=True))
    assert result["decision"] == "undecided" and not result["possible_deception"]
    assert last(*make(prior="owner"))["decision"] == "review"
    assert not last(*make(prior="owner"))["possible_deception"]


def test_labels_external_and_shadow_mode(site, tmp_path, monkeypatch):
    from hellix import trust
    from lab.legitimacy_signed import evaluate

    make, _, _, pins, start = site
    events = [start, *make(), *make(2, "denied")]
    (tmp_path / ".hellix").mkdir()
    (tmp_path / ".hellix/collectors.json").write_text(json.dumps(pins))
    monkeypatch.setattr(trust, "ROOT", tmp_path)
    raw = "\n".join(e.model_dump_json(exclude_none=True) for e in events)
    cases = investigate(raw.encode(), False)["cases"]
    assert [r["legitimacy"]["decision"] for c in cases for r in c.get("intent", [])] == [
        "supported",
        "review",
    ]
    a, b = [e.id for e in events if e.intent]
    real, swapped = [evaluate(events, trust.registry(), {a: i, b: 1 - i}) for i in range(2)]
    assert real["all"]["full"]["tp"] == 1 and swapped["all"]["full"]["tp"] == 0
    assert real["all"]["full"]["reasons"] == swapped["all"]["full"]["reasons"]
    for wrong in ({a: 0}, {a: 0, b: True}, {a: 0, b: 0, "extra": 1}):
        with pytest.raises(ValueError):
            evaluate(events, trust.registry(), wrong)


def test_history_free_features_and_grouping():
    pytest.importorskip("sklearn")
    pytest.importorskip("openpyxl")
    from lab.legitimacy_public import deduplicate, features

    assert features(3, 100, [10, 20, 0]) == features(3, 200, [40, 20])
    with pytest.raises(ValueError):
        features(1, 0, [34])
    x, n = deduplicate([("A", 0), ("a!", 1), ("B", 1), ("b", 1), ("C", 0)], {"c"})
    assert n == 5 and x == {"b": ("b", 1)}
