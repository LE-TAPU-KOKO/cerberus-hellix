import asyncio
import json
import subprocess
import sys
from copy import deepcopy

import httpx
import numpy as np
import pytest

from hellix.api import app
from hellix.rare import MODES, Screen, embed, encoder, split
from hellix.rare_session import process
from hellix.trust import ROOT


def start(n=256, pilot=16):
    return {
        "population": {
            "rows": [
                {"id": f"f{i}", "ms": i / 2, "sent": i + 100, "received": 10 * i, "packets": i + 1}
                for i in range(n)
            ],
            "pilot": pilot,
        }
    }


def reply(data):
    return process(json.dumps(data).encode())


def answer(out, value=True):
    return {
        "assignment": out["assignment"],
        "labels": dict.fromkeys(reversed(out["requested"]), value),
    }


def test_model_matches_study_and_implementation():
    model = json.loads((ROOT / "bench/rare-encoder.json").read_text())
    info = json.loads((ROOT / "docs/rare-results.json").read_text())
    assert encoder()[0] == info["encoder"]
    assert (
        model["training_hash"]
        == json.loads((ROOT / "docs/rare-inputs.json").read_text())["development"]
    )
    assert model["rows"] == 3 * 4096 and model["loss"][-1] < model["loss"][0]
    x = np.array([[1.0, 2.0, 3.0, 4.0]])
    weights = encoder()[3]
    v = x.T
    for m, b in (weights[:2], weights[2:]):
        v = np.tanh(m @ v + b[:, None])
    np.testing.assert_allclose(embed(x, weights), v.T, atol=1e-8)


@pytest.mark.parametrize("mode", MODES)
def test_no_evaluation_feedback(mode):
    x = np.random.default_rng(9).uniform(0, 100, size=(128, 4))
    p, t = split(128, "seed")
    one = Screen.build(x, p, t, mode)
    changed = x.copy()
    changed[t[1:]] *= 1e6
    two = Screen.build(changed, p, t, mode)
    answers = {}
    for i in range(8):
        q = one.query("s", answers)
        assert q == two.query("s", answers) and len(set(q)) == 4
        assert set(q) <= set(p) - set(answers)
        answers.update({k: bool(i % 2) for k in q})
    assert one.score(answers).rank[0] == two.score(answers).rank[0]
    with pytest.raises(ValueError):
        one.score({int(i): False for i in t[:16]})
    with pytest.raises(ValueError):
        Screen.build(x, p, p, mode)


@pytest.mark.parametrize(
    ("budget", "mode", "positive"),
    [(8, "fixed", True), (16, "active", False), (32, "raw", True), (16, "random", False)],
)
def test_closed_transcript(budget, mode, positive):
    data = start(pilot=budget)
    data["mode"] = mode
    assert reply(data)["stage"] == "lock population"
    data.update(seed="1" * 64, rounds=[])
    seen = set()
    for _ in range(budget // 4):
        out = reply(data)
        assert out["stage"] == "query" and not seen.intersection(out["requested"])
        seen.update(out["requested"])
        data["rounds"].append(answer(out, positive))
    frozen = reply(data)
    assert frozen["stage"] == "lock candidates" and len(seen) == budget
    assert not seen.intersection(r["id"] for r in frozen["hypotheses"])
    assert frozen["candidates"] == (128 if positive else 0)
    with pytest.raises(ValueError):
        reply(dict(data, audit_seed=data["seed"]))
    data["audit_seed"] = "2" * 64
    audit = reply(data)
    assert audit["cohort"] == frozen["cohort"]
    assert not seen.intersection(audit["requested"])
    data["audit"] = answer(audit, False)
    result = reply(data)
    assert result["labels_used"] == budget + (32 if positive else 0)
    assert result["deferred"] + len(result["review"]) + len(audit["requested"]) == 128
    assert result["review"] == [] and result["stage"] == "advisory only"
    assert result["hypotheses"] == frozen["hypotheses"]
    with pytest.raises(ValueError):
        reply(dict(data, audit_seed="3" * 64))


def test_bind_rounds_to_labels_mode_model_and_population():
    base = dict(start(), seed="1" * 64, rounds=[])
    for _ in range(2):
        base["rounds"].append(answer(reply(base)))
    other = deepcopy(base)
    key = next(iter(other["rounds"][0]["labels"]))
    other["rounds"][0]["labels"][key] = False
    for bad in [
        other,
        dict(base, mode="fixed"),
        dict(base, seed="9" * 64),
        dict(base, audit_seed="9" * 64),
        dict(base, rounds=base["rounds"][::-1]),
        dict(base, population=start(300)["population"]),
    ]:
        with pytest.raises(ValueError):
            reply(bad)
    for invalid in [1, None, "true"]:
        other["rounds"][0]["labels"][key] = invalid
        with pytest.raises(ValueError):
            reply(dict(other, rounds=other["rounds"][:1]))
    other["rounds"][0]["labels"][key] = True
    other["rounds"][0]["labels"]["extra"] = False
    with pytest.raises(ValueError):
        reply(other)


def test_api_and_command_line(tmp_path):
    data = dict(start(65), seed="b" * 64)

    def post(url, **kwargs):
        async def send():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
            ) as client:
                return await client.post(url, **kwargs)

        return asyncio.run(send())

    path = tmp_path / "local.json"
    path.write_text(json.dumps(data))
    out = subprocess.check_output([sys.executable, "-m", "hellix.rare_session", str(path)])
    assert json.loads(out) == post("/api/rare", json=data).json() == reply(data)
    assert post("/api/rare", content=b"{}").status_code == 415
    assert (
        post(
            "/api/rare", content=b'{"x":1,"x":2}', headers={"content-type": "application/json"}
        ).status_code
        == 422
    )
    for key in ("id", "ms", "label"):
        bad = deepcopy(data)
        if key == "ms":
            bad["population"]["rows"][1].update(bad["population"]["rows"][0], id="unique")
            bad["population"]["rows"][1]["ms"] = 0.00001
        else:
            bad["population"]["rows"][1][key] = "f0"
        res = post("/api/rare", json=bad)
        assert res.status_code == 422 and "f0" not in res.text


def test_rare_metric_excludes_untyped_families_and_handles_ties():
    from hellix.rare import Scores
    from lab.rare_study import evaluate, tie_weights

    x = np.zeros(100)
    x[0] = 1
    weights = tie_weights(x)
    assert weights[0] == 1 and np.isclose(weights.sum(), 20)
    assert np.allclose(weights[1:], 19 / 99)
    y = np.array([1, 1] + [0] * 98)
    tags = np.array(["rare"] + ["mixed"] * 99)
    r = evaluate(Scores(x, ((-100, -100),) * 100), y, tags, {"rare": 1, "mixed": 1}, "s")
    assert r["expected_rare"] == 1 and r["expected_hits"] == pytest.approx(1 + 19 / 99)
    assert r["top_hits"] == 2 and r["reviews"] == 0 and r["deferred"] == 100


def test_all_study_budgets_account_for_every_held_flow():
    info = json.loads((ROOT / "docs/rare-results.json").read_text())
    assert len(info["targets"]) == 5
    for site in info["targets"].values():
        for kind, panel in site.items():
            assert panel["pool"] + panel["test"] == panel["n"]
            if kind == "scarce":
                assert panel["positive"] + panel["pool_positive"] == 40
            assert set(panel["methods"]) == set(MODES)
            for series in panel["methods"].values():
                assert list(series) == ["8", "16", "32"]
                assert series["8"]["found"] <= series["16"]["found"] <= series["32"]["found"]
                for row in series.values():
                    assert row["expected_hits"] + row["expected_false"] == pytest.approx(20)
                    assert row["audit_labels"] + row["reviews"] + row["deferred"] == pytest.approx(
                        panel["test"]
                    )
                    assert 0 <= row["audit_labels"] <= 32
