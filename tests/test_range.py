"""Exercise the same Range -> Protect -> Studio data path as the browser."""

import json
from hashlib import sha256

import pytest
from fastapi import HTTPException
from test_api import request

from hellix import api, protect, sensor, workspace
from hellix import training_range as lab
from hellix.harness.pipeline import Job, run


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "DB", tmp_path / "range.db")
    monkeypatch.setattr(protect, "manager", protect.Manager())
    monkeypatch.setattr(
        sensor, "open_device", lambda key: pytest.fail("Range opened a live sensor")
    )


def post(route, **data):
    return request("POST", "/api/" + route, headers={"X-Hellix": "protect"}, json=data)


def replay(**data):
    return json.loads(post("range/run", **data).text.splitlines()[-1])


@pytest.mark.parametrize(
    ("room", "choice"), [(k, c) for k, (_, opts) in lab.ROOMS.items() for c in opts]
)
def test_all_paths(room, choice):
    data = {"room": room, "choice": choice}
    if room == "lab":
        data["labels"] = [False] * 8
    preview = post("range/preview", **data).json()
    assert not {"score", "outcome", "expected", "lesson"} & set(preview)
    assert all(e["verification"] == "verified" for e in preview["events"])
    assert protect.manager.listing()["sessions"] == []
    out = replay(**data)["result"]
    doc = request("GET", "/api/protect/" + out["id"]).json()
    result = out["report"]
    assert result == doc["result"]
    assert preview["snapshot"] == result["snapshot"] == sha256(doc["raw"].encode()).hexdigest()
    assert doc["mode"] == "demo" and result["planner"]["status"] == "offline"
    assert result["case"] == doc["exercise"]["focus"]
    studio = run(
        Job(
            raw=doc["raw"],
            focus=result["case"],
            sample=True,
            artifacts=doc["artifacts"],
            flows=doc.get("flows"),
        )
    )
    assert studio["outcome"] == result["outcome"]
    assert studio["agent"]["citations"] == result["agent"]["citations"]
    assert studio["ecosystem"] == result["ecosystem"]
    assert set(result["lesson"]["refs"]) <= {e["id"] for e in preview["events"]}
    asked = post(
        "protect/ask", id=doc["id"], digest=result["digest"], question="What happened?"
    ).json()
    assert "Simulation" in asked["answer"] and result["lesson"]["headline"] in asked["answer"]
    reopened = post("range/resume", id=doc["id"]).json()
    assert reopened["config"]["choice"] == choice
    assert reopened["receipt"]["report"] == result
    assert reopened["preview"] == preview
    assert len(protect.manager.listing()["sessions"]) == 1
    assert post("protect/delete", id=doc["id"]).json()["deleted"]


@pytest.mark.parametrize(
    ("room", "choice", "headline"),
    [
        ("bank", "regular", "Benign"),
        ("bank", "override", "Impact confirmed"),
        ("bank", "stopped", "Blocked"),
        ("bank", "dispute", "Inconclusive"),
        ("shop", "browse", "Benign"),
        ("shop", "skip", "Attempted"),
        ("shop", "receipt", "Inconclusive"),
        ("shop", "gate", "Blocked"),
        ("files", "match", "File linked"),
        ("files", "different", "Marker only"),
        ("files", "note", "No marker"),
        ("access", "team", "Supported"),
        ("access", "revoked", "Review"),
        ("access", "recent", "Undecided"),
        ("office", "aligned", "Supported"),
        ("office", "callback", "Review"),
        ("office", "parent", "Review"),
        ("office", "dependent", "Undecided"),
        ("office", "mutual", "Review"),
    ],
)
def test_verdict_and_context(room, choice, headline):
    r = replay(room=room, choice=choice)["result"]["report"]
    assert r["lesson"]["headline"] == headline
    if room in ("access", "office", "files"):
        assert r["outcome"] == "Inconclusive"


def test_same_transaction_and_missing_sources():
    data = {"room": "bank", "choice": "override", "amount": 1000}
    first = replay(**data)["result"]["report"]
    for id_, expected in [
        ("R-BC1000-6", "Attempted"),
        ("R-BC1000-4", "Impact suspected"),
        ("R-BC1000-3", "Attempted"),
    ]:
        result = replay(**data, omit=[id_])["result"]["report"]
        assert result["outcome"] == expected
        assert id_ not in result["agent"]["citations"] and result["snapshot"] != first["snapshot"]
    altered = replay(**data, omit=["R-BC1000-6"])["result"]
    reopened = post("range/resume", id=altered["id"]).json()
    assert (
        reopened["config"]["omit"] == ["R-BC1000-6"] and reopened["baseline"] == "Impact confirmed"
    )
    assert reopened["preview"]["snapshot"] == first["snapshot"]
    again = replay(**data)["result"]["report"]
    assert first["snapshot"] == again["snapshot"] and again["outcome"] == "Impact confirmed"
    doc, _ = lab.prepare(data)
    with pytest.raises(HTTPException, match="Only original sample"):
        api.prepare(doc["raw"].replace("INR 1000", "INR 9000").encode(), True)
    assert run(Job(raw=doc["raw"]))["outcome"] != "Impact confirmed"


@pytest.mark.parametrize(
    "bad",
    [
        {"room": "missing"},
        {"choice": "operator"},
        {"raw": "fake"},
        {"amount": 1000.0},
        {"provider": "cloud"},
        {"omit": ["R-BC1000-1"]},
        {"omit": ["R-BC10000-2"] * 2},
        {"omit": True},
        {"labels": False},
        {"omit": [f"R-BC10000-{n}" for n in range(1, 7)]},
        {"room": "lab", "choice": "learn", "labels": [1] * 8},
    ],
)
def test_allowlist(bad):
    data = {"room": "bank", "choice": "override", **bad}
    assert post("range/preview", **data).status_code == 422
    assert replay(**data)["status"] == 422
    assert not protect.manager.listing()["sessions"]


def test_training_is_blind():
    labels = []
    seen = set()
    for _ in range(2):
        batch = post("range/labels", labels=labels).json()["batch"]
        assert len(batch) == 4
        for row in batch:
            assert row["id"] not in seen
            assert set(row) == {"id", "sent", "received", "packets", "ms", "reason"}
            seen.add(row["id"])
            labels.append(row["sent"] > 10000)
    out = replay(room="lab", choice="learn", labels=labels)["result"]["report"]
    score = out["lesson"]["score"]
    assert score["correct"] == 8 and score["held"] == 256
    assert out["outcome"] == "Inconclusive" and "flows" in {s["key"] for s in out["stages"]}
    assert post("range/labels", labels=labels).status_code == 422


def test_active_capture_and_storage_isolation(monkeypatch):
    protect.manager.active = {"id": "capture"}
    assert replay(room="shop", choice="skip")["status"] == 409
    protect.manager.active = None
    monkeypatch.setattr(protect, "HISTORY", 1)
    pre = protect.manager.demo()
    replay(room="bank", choice="override")
    replay(room="shop", choice="gate")
    assert len(protect.manager.listing()["sessions"]) == 2
    assert protect.manager.get(pre["id"])["raw"] == api.demo()
    assert post("range/resume", id=pre["id"]).status_code == 422
