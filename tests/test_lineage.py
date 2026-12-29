from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException

from hellix.api import investigate, lineage_demo
from hellix.collector import attest
from hellix.lineage import components, evaluate_rows, path
from hellix.trust import Registry


def test_demo_registry_and_impact():
    raw = lineage_demo().encode()
    cases = investigate(raw, False, True)["cases"]
    rows = [r for c in cases for r in c.get("intent", [])]
    assert len(rows) == 16
    assert all(c["verdict"] == "Inconclusive" for c in cases)
    assert all(
        r["coordination"]["decision"] == "supported" and r["receipt"]["state"] == "matched"
        for r in rows
    )
    assert sum(r["lineage"]["decision"] == "review" for r in rows) == 3
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"origin-0", b"origin-1"), False, True)


@pytest.fixture
def site():
    pytest.importorskip("sklearn")
    from lab.lineage_signed import login, payment, setup

    keys, pins = setup("warehouse")
    start = login("warehouse", keys, 1)

    def make(**kw):
        return payment(start, keys, pins, **kw)

    def last(events):
        return list(evaluate_rows(events, Registry(pins)))[-1][1]["lineage"]

    return keys, pins, start, make, last


def test_transitive_roots_do_not_get_more_votes_when_bridge_missing(site):
    _, pins, _, make, last = site
    pins["registry-A"]["roots"] = ["a"]
    pins["registry-B"]["roots"] = ["a", "b"]
    pins["registry-C"]["roots"] = ["b"]
    groups = components(Registry(pins), "warehouse")
    assert len(set(groups.values())) == 3
    record = last(make(conflict=True, missing=(1, 4)))
    assert record["decision"] == "undecided"
    assert record["panel"]["valid"] == 2
    assert record["panel"]["conflicts"][0]["votes"] == 2
    assert last(make(conflict=True))["decision"] == "review"


@pytest.mark.parametrize("key", ["domain", "roots"])
def test_shared_upstream_legacy_domain(site, key):
    _, pins, _, make, last = site
    pins["registry-A"][key] = "FC-Organization" if key == "domain" else ["FC-Organization"]
    assert last(make())["decision"] == "undecided"


def test_conflicting_family_is_suppressed(site):
    _, pins, _, make, last = site
    pins["registry-A"]["roots"] = pins["registry-B"]["roots"]
    record = last(make(invent=(0,)))
    assert record["decision"] == "undecided"
    assert record["panel"]["divided"]
    assert record["panel"]["valid"] == 3


@pytest.mark.parametrize(
    "issue,reason",
    [
        ("roots", "unregistered origin"),
        ("old", "outside history window"),
        ("future", "outside history window"),
        ("mandate", "wrong mandate"),
        ("partial", "partial"),
        ("cycle", "control cycle"),
    ],
)
def test_report_validity(site, issue, reason):
    from lab.coordination_signed import link

    _, _, start, make, last = site

    def change(i, r):
        values = {
            "roots": {"roots": ("unknown",)},
            "old": {"as_of": start.at - timedelta(days=31)},
            "future": {"as_of": start.at},
            "mandate": {"digest": "1" * 64},
            "partial": {"complete": False},
            "cycle": {"links": (*r.links, link("org.parent", "supplier-unit"))},
        }
        return r.model_copy(update=values[issue])

    report = last(make(conflict=True, modify=change))
    assert report["decision"] == "undecided"
    assert all(x["status"] == reason for x in report["panel"]["reports"])


def test_transplant_or_duplicate_despite_outer_signature(site):
    keys, _, _, make, last = site
    batch = make()
    _, _, action, _ = batch
    b = action.intent.business
    claims = make(actor="someone-else", conflict=True)[2].intent.business.evidence.lineage

    def replace(values):
        evidence = b.evidence.model_copy(update={"lineage": values})
        intent = action.intent.model_copy(
            update={"business": b.model_copy(update={"evidence": evidence})}
        )
        e = action.model_copy(update={"intent": intent, "issuer": None, "signature": None})
        return last([*batch[:2], attest(e, action.issuer, keys[action.issuer].sign)])

    assert replace(claims)["panel"]["valid"] == 0
    assert replace((claims[0],) * 5)["panel"]["state"] == "repeated issuer"


@pytest.mark.parametrize("size", [2, 3, 4, 5])
def test_ring_broken_and_benign(site, size):
    from lab.lineage_signed import chain

    keys, pins, _, _, last = site

    def run(**opts):
        return last(list(reversed(chain("warehouse", keys, pins, 10, size, **opts))))

    r = run(adverse=True, hide=(1, 3))
    assert r["decision"] == "review"
    assert len(r["cycles"][0]["cases"]) == size - 1
    assert run()["decision"] == "undecided"
    assert not run(adverse=True, broken=True)["cycles"]
    assert run(adverse=True, hide=(0, 1, 2))["decision"] == "undecided"


def test_paths_are_ordered_bounded_and_simple():
    stamp = datetime.now(UTC)

    def edge(days, dest):
        return (stamp - timedelta(days=days), dest, dest)

    graph = {"a": [edge(2, "b")], "b": [edge(1, "c")]}
    assert path(graph, "a", "c", stamp)[0]["actors"] == ["a", "b", "c", "a"]
    assert path(graph, "a", "c", stamp, limit=1) == (None, True)
    for d in (2, 1, 0, 31):
        graph["a"] = [edge(d, "b")]
        graph["b"] = [edge(2, "c")]
        assert path(graph, "a", "c", stamp) == (None, False)
    graph = {a: [edge(i, b)] for i, (a, b) in enumerate(zip("edcba", "fedcb"), 1)}
    assert path(graph, "a", "f", stamp) == (None, False)


def test_independent_decision_retains_prior_finding(site):
    _, pins, _, make, last = site
    batch = make(prior_conflict=True)
    row = next(evaluate_rows(batch, Registry(pins)))[1]
    assert row["coordination"]["decision"] == "review"
    assert row["lineage"]["decision"] == "undecided"
    assert last(make(conflict=True, hide=(0, 1, 2, 3, 4)))["decision"] == "supported"


def test_exhaustive_majority_and_false_claims(site):
    from lab.lineage_signed import stress

    trials = stress()
    assert len(trials) == 52
    for row in trials:
        n = len(row["changed"])
        if row["condition"] == "omission":
            assert row["decision"] == ("review" if n <= 2 else "undecided")
        else:
            assert row["decision"] == ("review" if n >= 3 else "undecided" if n else "supported")


def test_complete_field_labels_required(site):
    from lab.lineage_signed import evaluate

    _, pins, _, make, _ = site
    batch = make(conflict=True)
    with pytest.raises(ValueError):
        evaluate(batch, Registry(pins), {})
    assert evaluate(batch, Registry(pins), {batch[2].id: 1})["unseen"]["full"]["tp"] == 1


def test_affiliation_changes_fabricated_majority(site):
    from lab.lineage_signed import related

    a, _, b, _ = related()
    assert (a["votes"], a["decision"]) == (3, "review")
    assert (b["votes"], b["decision"]) == (1, "undecided")


def test_suspended_origin_cannot_manufacture_majority(site):
    _, pins, _, make, last = site
    event = make(invent=(0, 1, 2))
    assert last(event)["decision"] == "review"
    pins["registry-A"]["lineage_suspended"] = True
    record = last(event)
    assert record["decision"] == "undecided"
    assert record["panel"]["reports"][0]["status"] == "suspended locally"
    assert record["panel"]["conflicts"][0]["votes"] == 2
    pins["registry-A"]["roots"] = ["origin-1", "origin-2"]
    assert last(event)["panel"]["groups"] == 3


def test_compromised_majority_with_loss_is_a_limit(site):
    _, _, _, make, last = site
    assert last(make(conflict=True, hide=(0, 1, 2), missing=(3, 4)))["decision"] == "supported"
    assert last(make(missing=(0, 1, 2, 3, 4)))["decision"] == "undecided"
