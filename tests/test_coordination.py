from datetime import timedelta

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from hellix.api import coordination_demo, investigate
from hellix.collector import attest
from hellix.coordination import evaluate_rows, grade
from hellix.schema import AuditWindow
from hellix.trust import Registry


def test_replay_isolated():
    raw = coordination_demo().encode()
    cases = investigate(raw, False, True)["cases"]
    rows = [r for case in cases for r in case.get("intent", [])]
    assert len(rows) == 9
    assert all(
        r["legitimacy"]["decision"] == "supported" and r["receipt"]["state"] == "matched"
        for r in rows
    )
    assert all(c["verdict"] == "Inconclusive" for c in cases)
    assert sum(r["coordination"]["new_conflict"] for r in rows) == 2
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"org.parent", b"org.other"), False, True)


@pytest.fixture
def setup():
    pytest.importorskip("sklearn")
    from lab.coordination_signed import authorities, login, transaction

    keys, pins = authorities("warehouse")
    start = login("warehouse", keys, 1)

    def make(pos=1, **kwargs):
        return transaction(start, keys, pos, **kwargs)

    def view(*events):
        return list(evaluate_rows([start, *events], Registry(pins)))[-1][1]["coordination"]

    return make, view, pins, start, keys


@pytest.mark.parametrize(
    "mode,state",
    [
        ("cycle", "control cycle"),
        ("duplicate", "duplicate link"),
        ("missing", "partial"),
        ("incomplete", "partial"),
        ("digest", "wrong mandate"),
    ],
)
def test_invalid_maps(setup, mode, state):
    from lab.coordination_signed import link

    make, view, *_ = setup

    def edit(g, r):
        links = g.links
        changes = {
            "cycle": {"links": (*links, link("org.parent", "supplier-unit"))},
            "duplicate": {"links": (*links, links[0])},
            "missing": {"links": links[1:]},
            "incomplete": {"complete": False},
            "digest": {"digest": "0" * 64},
        }
        return g.model_copy(update=changes[mode]), r

    record = view(*make(alter=edit))
    assert record["graph"]["state"] == state
    assert record["decision"] == "undecided"


def test_paths_and_provider_distinction(setup):
    make, view, *_ = setup
    graph = view(*make(conflict=True, thin=True))
    assert graph["new_conflict"]
    assert graph["graph"]["conflicts"][0]["paths"] == [
        ["supplier", "org.supplier-unit", "org.parent"],
        ["callback", "org.callback-unit", "org.parent"],
    ]
    shared = view(*make(shared=True))
    assert shared["graph"]["dependencies"][0]["kind"] == "provider"
    assert shared["decision"] == "undecided"
    assert view(*make(missing=True))["decision"] == "undecided"
    assert view(*make())["decision"] == "supported"


def test_window_consistency_and_sensitivity():
    with pytest.raises(ValidationError):
        AuditWindow(cases=12, errors=8, recent_errors=1)
    for n, err, recent, expected in [
        (39, 0, 0, "thin"),
        (100, 2, 0, "reliable"),
        (100, 5, 4, "adverse"),
        (100, 50, 0, "adverse"),
        (100, 3, 2, "uncertain"),
        (40, 2, 0, "uncertain"),
    ]:
        assert grade(AuditWindow(cases=n, errors=err, recent_errors=recent)) == expected


@pytest.mark.parametrize("days", [0, 31, -1])
def test_old_or_future_audits(setup, days):
    make, view, _, start, _ = setup

    def edit(g, r):
        return g, [x.model_copy(update={"as_of": start.at - timedelta(days=days)}) for x in r]

    result = view(*make(alter=edit))
    assert result["decision"] == "undecided"
    assert all(r["status"] == "out of window" for r in result["panel"]["reports"])


def test_pins_and_quorum(setup):
    make, view, pins, *_ = setup
    assert view(*make(alter=lambda g, r: (g, r[:1])))["decision"] == "undecided"
    assert view(*make(alter=lambda g, r: (g, r[:2])))["decision"] == "supported"
    pins["FC-AuditA"]["domain"] = pins["FC-AuditB"]["domain"]
    assert view(*make())["panel"]["state"] == "invalid panel"


def test_disallow_reused_signatures_even_with_valid_outer_event(setup):
    make, view, _, _, keys = setup
    pulse, event, _ = make()
    other = make(actor="other-actor", conflict=True)[1].intent.business.evidence
    business = event.intent.business
    evidence = business.evidence.model_copy(
        update={"organization": other.organization, "audits": other.audits}
    )
    modified = event.intent.model_copy(
        update={"business": business.model_copy(update={"evidence": evidence})}
    )
    new = event.model_copy(update={"issuer": None, "signature": None, "intent": modified})
    record = view(pulse, attest(new, event.issuer, keys[event.issuer].sign))
    assert record["decision"] == "undecided"
    assert record["graph"]["state"] == "invalid signature"
    assert all(a["status"] == "invalid signature" for a in record["panel"]["reports"])


def test_reversal_requires_earlier_event_and_matching_adverse_role(setup):
    from lab.coordination_signed import BAD, login, transaction

    make, view, _, start, keys = setup
    first = login("warehouse", keys, 0)
    history = [first, *transaction(first, keys, 1, actor=start.principal)]
    current = make(actor=first.principal, adverse=True, dishonest=(0,))
    assert not view(*current)["reversals"]
    result = view(*current, *history)
    assert result["new_conflict"]
    assert result["reversals"][0]["prior_case"] == history[2].transaction
    unrelated = make(
        actor=first.principal,
        alter=lambda g, r: (g, [a.model_copy(update={"standing": BAD}) for a in r]),
    )
    assert view(*history, *unrelated)["decision"] == "undecided"
    late = login("warehouse", keys, 90000)
    history = [first, *transaction(first, keys, 1, actor=late.principal)]
    row = list(
        evaluate_rows(
            [*history, late, *transaction(late, keys, 1, actor=first.principal)], Registry(setup[2])
        )
    )[-1][1]
    assert not row["coordination"]["reversals"]


def test_matched_stress_and_field_integrity(setup):
    from lab.coordination_signed import evaluate, stress

    cases = stress()
    assert len(cases) == 9
    assert [x["decision"] for x in cases] == ["review"] * 4 + ["undecided"] * 5
    assert all(x["panel"] == "reliable" for x in cases[4:7])
    make, _, pins, start, _ = setup
    events = [start, *make(conflict=True)]
    with pytest.raises(ValueError):
        evaluate(events, Registry(pins), {})
    assert evaluate(events, Registry(pins), {events[2].id: 1})["first"]["full"]["tp"] == 1


def test_no_tied_or_future_sign_leakage():
    pytest.importorskip("sklearn")
    from lab.coordination_public import temporal

    votes = [(1, "a", "b", 1), (1, "b", "a", -1), (2, "a", "b", -1)]
    x = temporal(votes)
    assert not x[:2].any()
    assert x[2, 7] == -1 and x[2, 11] == 1
    assert (x == temporal(votes[:-1] + [(2, "a", "b", 1)])).all()
    assert (
        temporal(votes, blind=True) == temporal([(t, u, v, -s) for t, u, v, s in votes], blind=True)
    ).all()


def test_tied_events_do_not_supply_each_others_history(setup, monkeypatch):
    from hellix import legitimacy
    from lab.coordination_signed import first_appearances, login, transaction

    make, _, pins, start, keys = setup
    first = login("warehouse", keys, 0)
    records = [
        first,
        *transaction(first, keys, 1, actor=start.principal),
        start,
        *make(actor=first.principal, adverse=True),
    ]
    trust = Registry(pins)
    rows = list(legitimacy.evaluate_rows(records, trust))
    e, r, receipt = rows[0]
    assert first_appearances(rows) == {e.id}
    # Isolate the coordination stage using two already-verified rows.
    rows[0] = (e.model_copy(update={"at": rows[1][0].at}), r, receipt)
    assert len(first_appearances(rows)) == 2
    monkeypatch.setattr(legitimacy, "evaluate_rows", lambda *_: iter(rows))
    assert all(not row["coordination"]["reversals"] for _, row, _ in evaluate_rows(records, trust))


def test_signed_but_untruthful_map_is_a_trust_boundary(setup):
    make, view, *_ = setup

    def omit_affiliation(g, r):
        return g.model_copy(update={"links": g.links[:-1]}), r

    assert view(*make(conflict=True, alter=omit_affiliation))["decision"] == "supported"
