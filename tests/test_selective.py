import base64
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import uncertainty
from hellix.api import investigate, select_demo
from hellix.collector import attest, sign_context
from hellix.ingest import parse
from hellix.selective import Channel, allocate, entropy
from hellix.trust import Registry, registry


def sample():
    raw = select_demo().encode()
    report = investigate(raw, False, True)
    return [next(iter(c["graph"]["context"].values())) for c in report["cases"]]


def test_uncertainty_bayes_and_value():
    strong = Channel("test", 0.98, 0.01)
    weak = Channel("test", 0.51, 0.49)
    assert entropy(0.5) == 1 and entropy(0) == 0
    assert strong.value(0.5) > weak.value(0.5)
    assert strong.update(0.6, "unavailable") == 0.6
    assert strong.update(0.6, "consistent") < 0.6 < strong.update(0.6, "conflict")
    assert Channel("none", 0.9, 0.1, 0).value(0.5) == 0
    with pytest.raises(ValueError):
        Channel("bad", 1.0, 1.0)


def test_budget_site_local_and_selection():
    p = np.array([0.4, 0.5, 0.9, 0.5, 0.4, 0.4])
    g = np.array([0.0, 1.0, 0.1, 1.0, 0.0, 0.99])
    s = [1, 1, 1, 2, 2, 3]
    assert np.flatnonzero(allocate(p, g, s, 0.5, "value")).tolist() == [1, 3]
    assert np.flatnonzero(allocate(p, g, s, 0.5, "risk")).tolist() == [2, 3]
    assert allocate(p, g, s, 0, "random").sum() == 0
    with pytest.raises(ValueError):
        allocate(p, g, s, -1, "value")
    for method in ("random", "entropy", "value", "risk"):
        assert np.array_equal(allocate(p, g, s, 0.5, method), allocate(p, g, s, 0.5, method))


def test_no_reply_and_decision_isolation(monkeypatch):
    before, consistent, missing, conflict = sample()
    assert before["selective"]["reply"] == "not requested"
    assert consistent["selective"]["after"] < consistent["selective"]["prior"]
    assert missing["selective"]["after"] == missing["selective"]["prior"]
    assert missing["selective"]["final"] == "undecided"
    assert conflict["selective"]["final"] == "review"
    assert missing["selective"]["prior"] == conflict["selective"]["prior"]
    assert uncertainty.plan({**conflict, "first": False})["status"] == "returning account"
    assert uncertainty.plan({**conflict, "managed": None})["status"] == "incomplete features"

    def unavailable():
        raise OSError()

    monkeypatch.setattr(uncertainty, "card", unavailable)
    result = investigate(select_demo().encode(), False, True)
    assert all(c["verdict"] == "Inconclusive" for c in result["cases"])
    assert sample()[3]["selective"]["status"] == "calibration unavailable"


def test_off_policy_and_cross_request():
    orig = parse(select_demo())
    proposal = uncertainty.plan(sample()[-1])
    assert (
        uncertainty.resolve(proposal, orig[-1], registry(True), False)["reply"] == "not requested"
    )
    assert (
        uncertainty.resolve(proposal, orig[-1], registry(False), True)["reply"] == "invalid request"
    )
    changed = orig[-1].model_copy(update={"check": orig[1].check})
    assert registry(True).verify(changed) == "invalid signature"


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("stale", "stale"),
        ("early", "out of order"),
        ("future", "outside validity window"),
        ("wrong", "different method"),
        ("shared", "shared trust domain"),
        ("altered", "invalid binding or signature"),
        ("valid", "conflict"),
    ],
)
def test_fourth_collector(case, expected):
    src = parse(select_demo())[-1]
    keys = {
        k: Ed25519PrivateKey.generate()
        for k in ["Directory", "Device", "Authorization", "Verification"]
    }
    trust = Registry(
        {
            name: {
                "domain": "Device" if case == "shared" and name == "Verification" else name,
                "service": src.service,
                "source": name,
                "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
            }
            for name, key in keys.items()
        }
    )
    login = src.model_copy(
        update={"signature": None, "issuer": None, "directory": None, "device": None, "check": None}
    )
    fields = {}
    for name, source in [
        ("directory", "Directory"),
        ("device", "Device"),
        ("check", "Verification"),
    ]:
        updates = {"issuer": source, "signature": None}
        if name == "check":
            if case == "stale":
                updates["observed"] = src.at - timedelta(minutes=8)
            if case == "early":
                updates["observed"] = src.directory.issued
            if case == "future":
                updates["issued"] = src.at
            if case == "wrong":
                updates["method"] = "inventory"
        claim = getattr(src, name).model_copy(update=updates)
        signed = sign_context(login, claim, keys[source].sign)
        if case == "altered" and name == "check":
            signed = signed.model_copy(update={"result": "consistent"})
        fields[name] = signed
    event = attest(login.model_copy(update=fields), "Authorization", keys["Authorization"].sign)
    proposal = uncertainty.plan(sample()[-1])
    result = uncertainty.resolve(proposal, event, trust, True)
    assert result["reply"] == expected
    assert (result["final"] == "review") == (case == "valid")
    if case != "valid":
        assert result["prior"] == result["after"]


def test_masking_org_holdout_and_conformal_ties():
    pytest.importorskip("duckdb")
    pytest.importorskip("sklearn")
    from lab.select_guide import Estimator, split
    from lab.select_metrics import conformal

    data = [(i, "group", str(i % 2), i % 4, i % 2) for i in range(100)]
    train, cal, test = split(data)
    sets = [{r[0] for r in rows} for rows in (train, cal, test)]
    assert len(set.union(*sets)) == sum(map(len, sets))
    model = Estimator(train)
    changed = [(org, cat, "changed", 0, 1 - y) for org, cat, _, _, y in test]
    for a, b in zip(model.queue(test), model.queue(changed), strict=True):
        np.testing.assert_array_equal(a, b)
    orig = model.read(test, model.queue(test), "missing")
    assert np.array_equal(orig[0], model.queue(test)[1])
    assert orig[1].sum() == 0
    y = np.array([0, 1] * 30)
    p = np.full(len(y), 0.5)
    result = conformal(y, p, y, p)
    assert result["double"] == len(y) and result["singleton_error"] is None


def test_published_selection_invariants():
    docs = Path(__file__).resolve().parents[1] / "docs"
    for name in ["guide", "transfer"]:
        data = json.loads((docs / f"select-{name}.json").read_text())
        policies = data["policies"]
        for r in policies.values():
            assert r["answered"] <= r["asked"] <= r["n"]
            c = r["conformal"]
            assert c["double"] + c["empty"] + c["singleton"] == r["n"]
        assert policies["none"]["brier"] == policies["missing"]["brier"]
        assert len({policies[k]["asked"] for k in ["risk", "value", "random", "entropy"]}) == 1
    signed = json.loads((docs / "select-signed.json").read_text())
    assert signed["missing"]["value"]["tp"] == signed["expected"]["none"]["tp"]
    assert signed["expected"]["value"]["asked"] <= signed["expected"]["value"]["scored"] // 5
