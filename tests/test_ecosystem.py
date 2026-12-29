"""End-to-end policy, disclosure and evidence boundaries for 0.22."""

import base64
import json
from hashlib import sha256

import pytest
from test_api import request

from hellix import api, workspace
from hellix.ecosystem import analysis
from hellix.transparency import digest

SENSITIVE = "DO-NOT-COPY-23921"
AT = "2026-01-01T00:00:00Z"
TEST = {
    "id": "A",
    "at": AT,
    "transaction": "t",
    "service": "s",
    "kind": "request",
    "detail": "GET /",
    "trace": "a" * 32,
}


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(workspace, "DB", tmp_path / "work.sqlite3")


def send(live=False, **changes):
    return request(
        "POST",
        "/api/pipeline" + ("/live" if live else ""),
        json={"raw": api.demo(), "sample": True, **changes},
    )


def item(tool, obj, event="E-101"):
    return {"tool": tool, "content": json.dumps(obj), "event": event}


def test_demo_evidence_journal_and_policy():
    reports = request("GET", "/api/tool-demo").json()
    assert reports == api.demo_tools()
    clean = send().json()
    out = send(artifacts=reports, remember=True).json()
    tools = out["ecosystem"]
    assert out["agent"]["citations"] == clean["agent"]["citations"]
    assert out["outcome"] == clean["outcome"] == "Impact confirmed"
    assert tools["sigma"]["rules"] == 13 and len(tools["matches"]) == 8
    assert tools["manifest"] == digest(tools["imports"])
    assert tools["techniques"] == ["T1059", "T1552.001"]
    assert tools["shared_files"] == [sha256(base64.b64decode(reports[1]["content"])).hexdigest()]
    matched = next(m for m in tools["matches"] if "static_match" in m["fields"])
    assert matched["slots"] == [1, 2, 3, 4] and matched["events"] == ["E-101", "E-103"]
    assert "tools" in out["brief"]["triggers"]
    assert all(i["state"] == "accepted" and "content" not in i for i in tools["imports"])
    record = request("GET", "/api/receipts/" + out["saved"]).json()
    assert record["tools_digest"] == digest(tools)
    assert record["digest"] == out["digest"] and "ecosystem" not in record
    doc = json.dumps(out["finding"])
    assert "Simulation" in doc and "ref-" in doc
    assert all(k not in doc for k in ("HX-1042", "E-101", "payments.api", "E-105", "invoice-1"))


def test_secrets_never_reach_result_or_receipt():
    secret = item(
        "trufflehog",
        {
            "Verified": True,
            "DetectorName": SENSITIVE,
            "Raw": SENSITIVE,
            "ExtraData": {"value": SENSITIVE},
        },
    )
    secret["content"] += "\n" + json.dumps({"Verified": False, "DetectorName": SENSITIVE})
    head = item("webcheck", {"Content-Type": "application/json", "Set-Cookie": [SENSITIVE]})
    raw = item("yara", {})
    raw["content"] = base64.b64encode(("-----BEGIN PRIVATE KEY-----" + SENSITIVE).encode()).decode()
    response = send(remember=True, artifacts=[secret, head, raw])
    assert SENSITIVE not in response.text and raw["content"] not in response.text
    data = response.json()["ecosystem"]["imports"]
    assert data[0]["facts"] == {
        "findings": 2,
        "detectors": 1,
        "secret": True,
        "reported_verified": 1,
    }
    assert len(data[1]["facts"]["missing"]) == 4
    assert data[2]["facts"]["key_marker"]
    assert SENSITIVE.encode() not in workspace.DB.read_bytes()


def test_mixed_failure_and_case_binding():
    capa = api.demo_tools()[0]
    invalid = [
        dict(capa, sha256="0" * 64),
        dict(capa, content='{"test":1,"test":2}'),
        dict(capa, content="{" + SENSITIVE),
        dict(capa, event="E-103"),
        dict(capa, tool="osquery"),
        dict(capa, tool="yara", content="####"),
    ]
    out = send(artifacts=[capa, capa, *invalid]).json()
    assert [r["state"] for r in out["ecosystem"]["imports"]] == ["accepted", "duplicate"] + [
        "rejected"
    ] * len(invalid)
    assert out["warnings"] and SENSITIVE not in json.dumps(out)
    assert send(focus="HX-1039", artifacts=[capa]).status_code == 422
    assert send(artifacts=[capa] * 17).status_code == 422
    assert send(artifacts=[dict(capa, version="invalid")]).status_code == 422
    assert send(artifacts=[dict(capa, tool="shell")]).status_code == 422


@pytest.mark.parametrize("tool", list(analysis.NAMES))
def test_invalid_inputs_do_not_break_other_reports(tool, monkeypatch):
    monkeypatch.setattr(analysis, "LIMIT", 140)
    accepted = item("webcheck", {"date": "Today"})
    wrong = item(tool, {})
    big = dict(wrong, content="a" * 200)
    if tool == "yara":
        wrong["content"] = "!?"
    result = send(artifacts=[accepted, wrong, big]).json()
    assert [i["state"] for i in result["ecosystem"]["imports"]] == [
        "accepted",
        "rejected",
        "rejected",
    ]
    assert result["outcome"] == "Impact confirmed"


def test_rule_pack_controls():
    rules, stamp = analysis.rules()
    assert len(stamp) == 64
    for rule in rules:
        fields = rule["detection"]["selection"]
        facts = {k: {v[0] if isinstance(v, list) else v: {"test"}} for k, v in fields.items()}
        assert analysis.match(rule, facts)
        for k in facts:
            assert not analysis.match(
                rule, {name: data for name, data in facts.items() if name != k}
            )
    assert not analysis.scan(b"ordinary local document")["matches"]
    assert analysis.scan(b"PK vbaProject.bin")["macro_marker"]
    assert analysis.scan(b"MZ" + bytes(58) + bytes([64, 0, 0, 0]) + b"PE" + bytes(2))[
        "matches"
    ] == ["PortableExecutable"]


def test_optional_dependency_failure(monkeypatch):
    def broken():
        raise ImportError(SENSITIVE)

    monkeypatch.setattr(analysis, "scanner", broken)
    monkeypatch.setattr(analysis, "rules", broken)
    result = send(artifacts=api.demo_tools()).json()
    assert (
        result["outcome"] == "Impact confirmed"
        and result["ecosystem"]["sigma"]["state"] == "unavailable"
    )
    assert not result["rules"] and result["ecosystem"]["imports"][1]["state"] == "rejected"
    assert "unavailable" in result["finding"]["data"]["description"]
    assert SENSITIVE not in json.dumps(result)


def test_otlp_opa_declarations_do_not_verify_impact():
    span = {"traceId": TEST["trace"], "spanId": "1" * 16, "status": {"code": 2}, "name": SENSITIVE}

    def trace(*spans):
        return item(
            "otlp",
            {
                "resourceSpans": [
                    {
                        "resource": {
                            "attributes": [{"key": "service.name", "value": {"stringValue": "s"}}]
                        },
                        "scopeSpans": [{"spans": spans}],
                    }
                ]
            },
            "A",
        )

    decision = {
        "input": {"service": "s", "transaction": "t", "other": SENSITIVE},
        "result": False,
        "decision_id": SENSITIVE,
    }
    mixed = [
        trace(span),
        trace(dict(span, traceId="b" * 32)),
        trace(span, span),
        trace(dict(span, spanId="0" * 16)),
        item("opa", [decision], "A"),
        item("opa", [decision, decision], "A"),
        item("opa", dict(decision, result="false"), "A"),
        item("opa", dict(decision, input={"service": "s", "transaction": "other"}), "A"),
    ]
    out = send(raw=json.dumps(TEST), sample=False, artifacts=mixed).json()
    assert SENSITIVE not in json.dumps(out)
    assert [r["state"] == "accepted" for r in out["ecosystem"]["imports"]] == [
        True,
        False,
        False,
        False,
        True,
        False,
        False,
        False,
    ]
    assert out["outcome"] == "Inconclusive"
    assert len(out["rules"]) == 1 and out["ecosystem"]["matches"][0]["slots"] == [1]


@pytest.mark.parametrize("number", ["89", "79", "22", "78", "918", "611"])
def test_reported_class_control(number):
    report = {
        "timestamp": AT,
        "event_type": "alert",
        "dest_ip": "192.0.2.1",
        "flow_id": 7,
        "tx_id": 1,
        "alert": {
            "signature_id": 1,
            "signature": "Training observation",
            "metadata": {"cwe_id": ["CWE-" + number, "unknown"]},
        },
    }
    artifacts = [
        item("suricata", r, "L1")
        for r in (report, dict(report, flow_id=7.3), dict(report, tx_id=8))
    ]
    out = send(sample=False, raw=json.dumps(report), artifacts=artifacts).json()
    good, *bad = out["ecosystem"]["imports"]
    assert good["facts"]["reported_classes"][0].startswith("CWE-" + number + " ")
    assert all(r["state"] == "rejected" for r in bad)
    assert out["outcome"] != "Impact confirmed" and len(out["rules"]) == 1


def test_zeek_scope():
    row = {"uid": "abc", "trans_depth": 1, "ts": 1, "id.resp_h": "192.0.2.2", "status_code": 503}
    out = send(
        raw=json.dumps(row),
        sample=False,
        artifacts=[item("zeek", row, "L1"), item("zeek", dict(row, uid="different"), "L1")],
    ).json()
    valid, invalid = out["ecosystem"]["imports"]
    assert valid["facts"]["http_errors"] == 1 and invalid["state"] == "rejected"
    assert out["ecosystem"]["matches"][0]["events"] == ["L1", "L1.r"]


def test_har_data_minimization_and_errors():
    entry = {
        "startedDateTime": AT,
        "time": 12.5,
        "request": {
            "method": "GET",
            "url": "https://shop.example/" + SENSITIVE + "?key=" + SENSITIVE,
            "cookies": [SENSITIVE],
        },
        "response": {"status": 503, "content": {"text": SENSITIVE}},
    }

    def convert(row):
        return request("POST", "/api/har", json={"log": {"version": "1.2", "entries": [row]}})

    response = convert(entry)
    assert SENSITIVE not in response.text
    doc = response.json()
    assert doc["requests"] == 1 and doc["events"] == 2
    req, resp = map(json.loads, doc["raw"].splitlines())
    assert (
        req["shape"]["parameters"] == 1
        and req["detail"] == "GET /"
        and resp["at"].endswith("012500Z")
    )
    out = send(raw=doc["raw"], sample=False).json()
    assert out["outcome"] != "Impact confirmed" and len(out["rules"]) == 1
    assert convert(dict(entry, response={"status": 0})).json()["events"] == 1
    for bad in (
        {},
        dict(entry, time=-2),
        dict(entry, request={"url": "https://user:pwd@example.org", "method": "GET"}),
        dict(entry, response={"status": True}),
    ):
        assert convert(bad).status_code == 422


def test_stream_order_errors_and_withholding():
    def stream(**args):
        response = send(live=True, **args)
        assert response.headers["content-type"].startswith("application/x-ndjson")
        return list(map(json.loads, response.text.splitlines()))

    messages = stream(artifacts=api.demo_tools())
    result = messages[-1]["result"]
    assert result["stages"] == [m["stage"] for m in messages if "stage" in m]
    assert [m["phase"] for m in messages if "phase" in m] == [s["key"] for s in result["stages"]]
    assert all(step["ms"] >= 0 for step in result["stages"])
    assert SENSITIVE not in json.dumps(messages[:-1])
    partial = stream(budget=1, artifacts=api.demo_tools())[-1]["result"]
    assert partial["state"] == "budget exhausted" and not set(partial) & {
        "ecosystem",
        "outcome",
        "finding",
    }
    bad = stream(raw=SENSITIVE)[-1]
    assert bad["status"] == 422 and SENSITIVE not in str(bad)
