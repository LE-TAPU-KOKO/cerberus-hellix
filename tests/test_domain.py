import json
from datetime import timedelta

import numpy as np
import pytest

from hellix.api import investigate, select_demo
from hellix.domain import MODEL, encode, intervene, predict, primary
from hellix.ingest import parse
from hellix.reliability import Audit, Observation, digest, gate, load, scope, token
from hellix.trust import registry


def test_causal_history_and_ties():
    one = (10, "a", "g", "d")
    two = (10, "a", "h", "f")
    three = (11, "a", "g", "f")
    rows = list(encode([one, two, three]))
    assert rows[:2] == list(encode([two, one]))[::-1]
    assert rows[0][0] and rows[1][0] and not rows[2][0]
    assert not rows[2][4] and not rows[2][11]
    assert rows == list(encode([one, two, three, (100, "z", "m", "d")]))[:3]
    assert rows == list(encode([(10, "b", "w", "i"), (10, "b", "y", "o"), (11, "b", "w", "o")]))
    with pytest.raises(ValueError):
        list(encode([three, one]))


def test_invariant_clock_and_sensor_model():
    a = np.array(list(encode([(4, "a", "g", "d"), (800, "b", "h", "d")])), dtype=np.float32)
    b = intervene(a, -5, True)
    assert np.array_equal(a[:, :8], b[:, :8])
    assert not b[:, 10:].any() and a[:, 10:].any()
    np.testing.assert_allclose(intervene(b, 5)[:, :10], a[:, :10], atol=1e-6)
    scores, h = predict(primary(), a)
    assert h.shape == (2, 48) and (scores > 0).all() and (scores < 1).all()
    with pytest.raises(ValueError):
        predict({**primary(), "features": []}, a)


def sample():
    e = parse(select_demo())[-1]
    trust = registry(True)
    report = investigate(select_demo().encode(), False, True)
    r = report["cases"][-1]["graph"]["context"][e.id]
    return e, trust, r


def row(e, trust, i, days=1):
    at = e.at - timedelta(days=days)
    return Observation(
        scope=scope(e, trust),
        token=digest(i),
        at=at,
        available=at + timedelta(seconds=i + 1),
        mark=int(i % 5 == 0),
        reply="conflict" if i % 5 == 0 else "consistent",
    )


def test_withhold_unvalidated_check_in_demo():
    e, trust, r = sample()
    fixed = r["selective"]
    assert r["transfer"]["first"]
    assert fixed["final"] == "review"
    assert fixed["quality"]["status"] == "no prior audit"
    assert fixed["quality"]["after"] == fixed["prior"]
    assert fixed["quality"]["final"] == "undecided"
    assert gate(fixed, e, trust, None)["status"] == "invalid local audit"


def test_audit_time_scope_duplicates_and_replay(tmp_path):
    e, trust, _ = sample()
    r = row(e, trust, 1)
    with pytest.raises(ValueError):
        Audit([r, r])
    with pytest.raises(ValueError):
        Observation.model_validate({**r.model_dump(), "available": r.at})
    path = tmp_path / "audit.json"
    path.write_text("[" + r.model_dump_json() + "]")
    assert load(path).past(r.scope, e.at, token(e)) == [r]
    assert not Audit([r]).past(r.scope, r.available, token(e))
    assert not Audit([r]).past(digest("other key"), e.at, token(e))
    assert not Audit([r]).past(r.scope, e.at, r.token)
    assert not Audit([row(e, trust, 2, 31)]).past(r.scope, e.at, token(e))
    assert Audit([row(e, trust, i) for i in range(500)]).past(r.scope, e.at, token(e))[
        0
    ].token == digest(100)


def test_quality_intervals_and_drift():
    e, t, r = sample()
    f = r["selective"]
    rows = [row(e, t, i) for i in range(200)]
    g = gate(f, e, t, Audit(rows))
    assert g["used"] and f["prior"] < g["after"] <= g["high"]
    assert g["low"] <= g["after"] and g["high"] <= 1
    bad = [r.model_copy(update={"reply": "conflict"}) for r in rows[-55:]]
    assert gate(f, e, t, Audit(rows[:-55] + bad))["status"] == "recent drift"
    assert gate(f, e, t, Audit(rows[:15]))["status"] == "insufficient audit"
    missing = [r.model_copy(update={"reply": "unavailable"}) for r in rows]
    assert gate(f, e, t, Audit(missing))["status"] == "low availability"
    assert not gate({**f, "reply": "missing"}, e, t, Audit(rows))["used"]
    assert not gate(f, e, t, Audit([r.model_copy(update={"reply": "consistent"}) for r in rows]))[
        "used"
    ]


def test_complete_signed_audit_compiler():
    pytest.importorskip("sklearn")
    from lab.domain_verify import compile_audit

    events = [parse(select_demo())[-1]]
    e = events[0]
    label = {e.id: {"mark": 1, "available": e.at + timedelta(hours=2)}}
    rows, results = compile_audit(events, label, registry(True))
    assert len(rows) == 1 and rows[0].reply == results[0]["reply"]
    with pytest.raises(ValueError):
        compile_audit(events, {}, registry(True))
    with pytest.raises(ValueError):
        compile_audit(events, label, registry(False))
    with pytest.raises(ValueError):
        compile_audit(events * 2, label, registry(True))
    missing = parse(select_demo())[-2]
    with pytest.raises(ValueError):
        compile_audit([missing], {missing.id: label[e.id]}, registry(True))


def test_followup_rank_causal_ties_and_support():
    pytest.importorskip("duckdb")
    pytest.importorskip("sklearn")
    from lab.domain_extra import passed, ranks

    flags = ranks(
        list(range(99)) + [99, 99, 100, 101], [True] * 102 + [False], [0] * 99 + [1, 1, 1, 1]
    )
    assert np.flatnonzero(flags).tolist() == [99, 100]
    assert not passed({"first": {"recall": None, "background_per_100k": 0}})


def test_published_holdouts():
    def read(key):
        return json.loads(MODEL.with_name("domain-" + key + ".json").read_text())

    assert (
        read("results")["model_sha256"]
        == read("extra")["model_sha256"]
        == read("reset")["model_sha256"]
    )
    assert set(primary()["sources"]).isdisjoint(read("results")["sites"])
    assert primary()["cutoff"] == max(primary()["background99"].values())
    soc = read("extra")["soc"]
    assert (
        sum(site["first"]["marked"] for site in soc["by_site"])
        == soc["pooled"]["joint"]["first"]["marked"]
    )
    study = read("verification")
    assert study["stable"]["before"] == study["reversal"]["before"]
    assert (
        study["outage"]["after"]["guarded"]["brier"] == study["outage"]["after"]["prior"]["brier"]
    )
    assert (
        study["reversal"]["after"]["fixed"]["brier"]
        > study["reversal"]["after"]["guarded"]["brier"]
    )


def test_field_cold_start_has_no_audit_or_label_leakage():
    pytest.importorskip("sklearn")
    pytest.importorskip("duckdb")
    from lab.domain_field import field

    events = parse(select_demo())
    t = registry(True)
    labels = {e.id: int(i % 2) for i, e in enumerate(events)}
    result = field(events, t, labels, Audit())
    assert result["checks_on_first"]["guarded"]["applied"] == 0
    assert result["transfer"]["joint"]["first"]["n"] == 4
    other = field(events[::-1], t, {k: 1 - v for k, v in labels.items()}, Audit())
    assert other["transfer"]["joint"]["all"]["flags"] == result["transfer"]["joint"]["all"]["flags"]
    with pytest.raises(ValueError):
        field(events, t, {}, Audit())
    e = events[-1]
    with pytest.raises(ValueError):
        field(events, t, labels, Audit([row(e, t, 0).model_copy(update={"token": token(e)})]))


def test_runtime_reads_only_valid_local_audit(tmp_path, monkeypatch):
    from hellix import api, reliability
    from hellix.trust import Registry

    e, original, _ = sample()
    trust = Registry({k: pin.model_dump() for k, (pin, _) in original.pins.items()})
    path = tmp_path / "test.json"
    monkeypatch.setattr(reliability, "AUDIT", path)
    monkeypatch.setattr(api, "registry", lambda demo: original if demo else trust)

    def replay(demo):
        c = investigate(select_demo().encode(), False, demo)["cases"][-1]
        assert c["verdict"] == "Inconclusive"
        return c["graph"]["context"][e.id]["selective"]["quality"]

    path.write_text(json.dumps([row(e, trust, i).model_dump(mode="json") for i in range(200)]))
    assert replay(False)["used"]
    assert not replay(True)["used"]
    path.write_text('[{"token":1,"token":2}]')
    assert replay(False)["status"] == "invalid local audit"


def test_audit_consistency_and_invalid_timestamps():
    pytest.importorskip("sklearn")
    from hellix.reliability import update
    from lab.domain_verify import compile_audit

    assert update(1, 0, 1) == 1 and update(0, 1, 0) == 0
    events = parse(select_demo())
    e = events[1]
    t = registry(True)
    result = investigate(select_demo().encode(), False, True)["cases"][1]
    fixed = result["graph"]["context"][e.id]["selective"]
    guarded = gate(fixed, e, t, Audit(row(e, t, i) for i in range(200)))
    assert guarded["used"] and guarded["low"] <= guarded["after"] < fixed["prior"]
    unselected = events[0]
    with pytest.raises(ValueError):
        compile_audit([unselected], {unselected.id: {"mark": 0, "available": unselected.at}}, t)
