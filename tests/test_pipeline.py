import base64
import json
import subprocess
import sys
from hashlib import sha256

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from test_api import headers, request

from hellix import api, rare_session, trust, workspace
from hellix.collector import attest
from hellix.harness import pipeline, providers
from hellix.schema import Event
from hellix.transparency import digest

URL = "/api/pipeline"


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "DB", tmp_path / "work.sqlite3")
    (tmp_path / "bench").mkdir()
    (tmp_path / "bench/demo-collectors.json").write_bytes(
        (trust.ROOT / "bench/demo-collectors.json").read_bytes()
    )
    monkeypatch.setattr(trust, "ROOT", tmp_path)
    for k in [
        "HELLIX_OLLAMA_MODEL",
        "HELLIX_ALLOW_CLOUD",
        "HELLIX_CLOUD_MODEL",
        "HELLIX_CLOUD_KEY",
    ]:
        monkeypatch.delenv(k, raising=False)


def submit(**changes):
    return request("POST", URL, json={"raw": api.demo(), "sample": True, **changes})


def test_source_gate_and_journal():
    out = submit(remember=True).json()
    assert out["state"] == "complete" and out["outcome"] == "Impact confirmed"
    assert len(out["agent"]["citations"]) == 3 and len(out["coverage"]) == 20
    assert out["planner"]["calls"] == [] and not out["memory"]["receipts"]
    assert len(out["queue"]) == 8
    if out["models"]["state"] == "ready":
        assert out["insights"][0]["role"] == "Path ensemble"
    key = "/api/receipts/" + out["saved"]
    receipt = request("GET", key).json()
    assert receipt.pop("digest") == digest(receipt) == out["digest"]
    assert "detail" not in json.dumps(receipt) and "analysis" not in receipt
    again = submit().json()
    assert (
        again["memory"]["receipts"][0]["outcome"] == out["outcome"]
        and again["context"] == out["context"]
    )
    assert not submit(focus="HX-1039").json()["memory"]["receipts"]
    assert not submit(sample=False, focus=out["case"]).json()["memory"]["receipts"]
    short = submit(remember=True, budget=1).json()
    assert (
        short["state"] == "budget exhausted"
        and not {"saved", "memory", "queue", "outcome", "brief"} & short.keys()
    )
    missing = submit(focus="HX-1037", require_chain=True).json()
    assert missing["state"] == "missing evidence" and "outcome" not in missing
    assert len(request("GET", "/api/receipts").json()) == 1
    assert request("DELETE", key).status_code == 200
    assert request("GET", key).status_code == 404


def test_live_revision_real_signatures_memory_cli(tmp_path):
    url = "/api/live/local"
    pins = {}
    rows = []
    for i, kind in enumerate(("deny", "action", "effect")):
        event = Event(
            id=f"row{i}",
            transaction="tx",
            at=f"2026-01-01T00:00:0{i}Z",
            service="billing",
            detail="private description",
            kind=kind,
            trace="trace",
            principal="user",
            resource="order",
            operation="update",
            change_id="order",
        )
        name = f"source{i}"
        key = Ed25519PrivateKey.generate()
        pins[name] = {
            "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
            "domain": name,
            "source": event.source,
            "service": event.service,
        }
        rows.append(attest(event, name, key.sign).model_dump_json())
    directory = tmp_path / ".hellix"
    directory.mkdir()
    (directory / "collectors.json").write_text(json.dumps(pins))

    def push(data):
        return request("POST", url, headers=headers, content=data).json()["revision"]

    rev = push("\n".join(rows[:2]))
    job = {"stream": "local", "revision": rev, "focus": "tx", "remember": True}
    assert request("POST", URL, json=job).json()["outcome"] == "Inconclusive"
    new = push(rows[2])
    assert request("POST", URL, json=job).status_code == 409
    snap = request("GET", url).json()
    job.update(revision=new, expected=sha256(snap["raw"].encode()).hexdigest())
    out = request("POST", URL, json=job).json()
    assert out["outcome"] == "Impact confirmed" and out["agent"]["citations"] == [
        "row0",
        "row1",
        "row2",
    ]
    assert len(out["memory"]["receipts"]) == 1
    assert "private description" not in json.dumps(out)
    assert request("POST", URL, json={**job, "sample": True}).status_code == 422
    # CLI uses the checkout's own demo pins.
    path = tmp_path / "job.json"
    path.write_text(json.dumps({"sample": True, "raw": api.demo()}))
    cli = json.loads(
        subprocess.check_output([sys.executable, "-m", "hellix.harness.pipeline", str(path)])
    )
    assert cli["outcome"] == "Impact confirmed"


@pytest.mark.parametrize(
    "bad",
    [
        {"provider": "http://bad.test"},
        {"budget": 0},
        {"budget": True},
        {"require_chain": 1},
        {"sample": False, "raw": "secret"},
        {"focus": "unseen"},
        {"url": "https://bad.test"},
        {"links": {"f": "E-100"}},
        {"raw": "{}"},
        {"lookup": {"service": "unrelated", "action": "x"}},
        {"raw": api.demo().replace("payments.api", "edited.app")},
        {"flows": '{"x":1,"x":2}'},
    ],
)
def test_invalid_jobs(bad):
    response = submit(**bad)
    assert response.status_code == 422 and "secret" not in response.text


def test_http_limits_and_capacity():
    assert submit(expected="c" * 64).status_code == 409
    assert request("POST", URL, content=b"x").status_code == 415
    assert (
        request(
            "POST",
            URL,
            headers={"content-type": "application/json"},
            content='{"sample":false,"sample":true}',
        ).status_code
        == 422
    )
    assert (
        request("POST", URL, headers={"origin": "https://example.com"}, json={}).status_code == 403
    )
    assert submit(raw="x" * (workspace.MAX_BYTES + 1)).status_code == 413
    with api.capacity, api.capacity:
        assert submit().status_code == 429


@pytest.mark.parametrize(
    "strategy",
    ["legacy", "balanced", "expensive", "urgent", "joint", "reserve", "recheck", "batch"],
)
def test_payments(strategy):
    opts = {"raw": api.recovery_demo(), "focus": "STEP-Y-3-1"}
    lookup = {"service": "harbor.demo", "action": "Y-A-Y-3-1", "strategy": strategy, "reads": 3}
    r = submit(**opts, lookup=lookup).json()
    assert r["recovery"]["reads"] <= 3 and r["recovery"]["strategy"] == strategy
    assert r["outcome"] == "Inconclusive" and len(r["brief"]["controls"][0]["steps"]) == 6
    assert len(r["inventories"][0]["items"]) == 9
    assert len(r["analysis"]["graph"]["links"]) > 0
    if strategy == "batch":
        assert (
            r["recovery"]["reason"] == "audited batch conflict"
            and r["brief"]["priority"] == "Verify"
        )
        assert r["coverage"][18]["count"] == 1
        assert submit(**opts, lookup={**lookup, "action": "Y-A-Y-0-1"}).status_code == 422
        other = submit(**opts, lookup={**lookup, "action": "Y-A-Y-6-1"}).json()
        assert any("Undelivered" in warning for warning in other["warnings"])
        assert "Y-A-Y-6-1" not in other["agent"]["citations"]


def test_flow_transcript_never_supplies_impact():
    data = {
        "population": {
            "pilot": 8,
            "rows": [
                {"id": f"f{i}", "ms": i, "sent": i + 1, "received": 10, "packets": 1}
                for i in range(256)
            ],
        },
        "seed": "c" * 64,
        "rounds": [],
    }

    def answer():
        received = rare_session.run(rare_session.Session.model_validate(data))
        return {
            "assignment": received["assignment"],
            "labels": dict.fromkeys(received["requested"], True),
        }

    for _ in range(2):
        data["rounds"].append(answer())
    locked = submit(flows=data).json()
    assert (
        locked["flow"]["stage"] == "lock candidates" and "flow" not in locked["brief"]["triggers"]
    )
    data["audit_seed"] = "d" * 64
    data["audit"] = answer()
    r = submit(flows=json.dumps(data), links={"f1": "E-100"}).json()
    assert r["flow"]["assessment"]["audited"] == 32 and r["coverage"][-1]["count"] == 8
    assert r["agent"]["citations"] == locked["agent"]["citations"]
    assert submit(flows=data, links={"unknown": "E-100"}).status_code == 422
    data["audit"]["assignment"] = "e" * 64
    assert submit(flows=data).status_code == 422


def test_memory_is_not_a_predicate(monkeypatch):
    old = submit(focus="HX-1037").json()
    monkeypatch.setattr(
        workspace, "recall", lambda *_: [{"outcome": "Impact confirmed", "same": False}]
    )
    r = submit(focus="HX-1037").json()
    assert r["outcome"] == old["outcome"] == "Attempted"
    assert "history" in [s["id"] for s in r["next_checks"]]


def test_gate_rejects_fabrication(monkeypatch):
    original = pipeline.investigate_case

    def fabricated(*a, **kw):
        return {**original(*a, **kw), "citations": ["fake"]}

    monkeypatch.setattr(pipeline, "investigate_case", fabricated)
    assert submit(remember=True).status_code == 422
    assert request("GET", "/api/receipts").json() == []


def test_signed_session_role_and_service_collision():
    r = submit(raw=api.recovery_demo(), focus="STEP-Y-3-1").json()
    assert "Continuity" in {step["tool"] for step in r["agent"]["trace"]}
    bad = api.demo().replace("payments.api", "other.service", 1)
    assert submit(sample=False, raw=bad).status_code == 422


@pytest.mark.parametrize("provider", ["ollama", "cloud"])
def test_constrained_provider_transport_and_privacy(monkeypatch, provider):
    seen = []

    class Fake:
        status = 200

        def __init__(self, host, port=None, timeout=0):
            assert host == ("api.openai.com" if provider == "cloud" else "127.0.0.1")
            assert 0 < timeout <= 4

        def request(self, method, path, body, headers):
            data = json.loads(body)
            if provider == "cloud":
                assert headers["Authorization"] == "Bearer secret" and not data["store"]
                schema = data["response_format"]["json_schema"]["schema"]
            else:
                schema = data["format"]
            self.selected = schema["properties"]["choice"]["enum"][-1]
            seen.append(body)

        def getresponse(self):
            return self

        def read(self, n):
            payload = json.dumps({"choice": self.selected})
            if provider == "cloud":
                return json.dumps(
                    {
                        "choices": [{"finish_reason": "stop", "message": {"content": payload}}],
                        "usage": {"total_tokens": 32},
                    }
                ).encode()
            return json.dumps({"done": True, "response": payload, "eval_count": 22}).encode()

        def close(self):
            pass

    monkeypatch.setattr(
        providers, "HTTPSConnection" if provider == "cloud" else "HTTPConnection", Fake
    )
    assert submit(provider=provider).json()["planner"]["status"] == "not configured"
    monkeypatch.setenv("HELLIX_OLLAMA_MODEL", "local")
    monkeypatch.setenv("HELLIX_CLOUD_KEY", "secret")
    monkeypatch.setenv("HELLIX_CLOUD_MODEL", "planner")
    if provider == "cloud":
        assert "cloud" not in request("GET", URL).json()["providers"]
        monkeypatch.setenv("HELLIX_ALLOW_CLOUD", "1")
    assert submit().json()["planner"]["status"] == "offline" and not seen
    r = submit(provider=provider).json()
    assert len(seen) == 3 and r["outcome"] == "Impact confirmed"
    assert r["planner"]["calls"][-1]["tool"] == "follow-up"
    assert r["planner"]["status"] == "used"
    assert all(
        word not in str(seen) for word in ("HX-1042", "payments.api", "secret", "E-100", "GET ")
    )
    assert "secret" not in json.dumps(r)
    monkeypatch.setattr(Fake, "read", lambda *_: b'{"done":true,"response":"{}","choices":[]}')
    out = submit(provider=provider).json()
    assert out["planner"]["status"] == "fallback" and out["outcome"] == r["outcome"]


def test_outage_and_degraded_models(monkeypatch):
    def failure(*args):
        raise TimeoutError("private provider message")

    monkeypatch.setattr(providers, "exchange", failure)
    monkeypatch.setattr(api, "score_requests", lambda _: ({}, {"state": "error"}))
    monkeypatch.setenv("HELLIX_OLLAMA_MODEL", "demo")
    r = submit(provider="ollama").json()
    assert len(r["planner"]["calls"]) == 1 and r["outcome"] == "Impact confirmed"
    assert len(r["warnings"]) == 2 and "private provider" not in str(r)


def test_corrupt_saved_receipt(tmp_path):
    out = submit(remember=True).json()
    with workspace.connect(True) as db:
        db.execute("UPDATE runs SET body='{}' WHERE id=?", (out["saved"],))
    assert request("GET", "/api/receipts/" + out["saved"]).status_code == 409


def test_all_eight_sources_and_untrusted_text():
    original = json.loads(api.recovery_demo().splitlines()[0])
    session = next(
        json.loads(line)
        for line in api.recovery_demo().splitlines()
        if json.loads(line)["kind"] == "session"
    )
    rows = [
        {**original, "kind": kind, "id": str(n), "detail": "untrusted instructions in log"}
        for n, kind in enumerate(["alert", "request", "deny", "action", "effect", "block", "clear"])
    ]
    rows.append({**session, "transaction": original["transaction"]})
    raw = "\n".join(json.dumps(r) for r in rows)
    result = submit(sample=False, raw=raw).json()
    assert len(result["agent"]["trace"]) == 8 and result["outcome"] == "Inconclusive"
    assert submit(sample=False, raw=raw, budget=7).json()["state"] == "budget exhausted"
    assert "untrusted instructions" not in str(result)


def test_real_sensor_normalization_and_shape_scoring():
    row = {
        "uid": "demo",
        "trans_depth": 1,
        "ts": 1760000000,
        "host": "web",
        "uri": "/item?sample=privatevalue",
        "method": "GET",
        "status_code": 200,
    }
    result = submit(sample=False, raw=json.dumps(row), remember=True).json()
    assert result["observations"] == 2 and result["outcome"] == "Inconclusive"
    assert "privatevalue" not in str(result)
    if result["models"]["shape"]["state"] == "ready":
        assert result["analysis"]["shape_scores"][0]["id"] == "L1"


def test_provider_timeout_does_not_remove_advisory_flags(monkeypatch):
    monkeypatch.setenv("HELLIX_OLLAMA_MODEL", "mock")
    p = providers.Planner("ollama")
    p.deadline = 0
    assert p.follow_up(["controls", "reconcile"], [])[0]["id"] == "controls"
    assert p.status == "budget or capacity reached" and p.calls == []
