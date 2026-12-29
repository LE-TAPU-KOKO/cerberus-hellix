import json
import socket
import struct

import pytest
from test_api import request

from hellix import protect, sensor, workspace
from hellix.harness import pipeline

BASE = "/api/protect"
headers = {"X-Hellix": "protect"}


def post(action, **body):
    return request("POST", BASE + "/" + action, headers=headers, json=body)


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(workspace, "DB", tmp_path / "test.db")
    monkeypatch.setattr(protect, "manager", protect.Manager())
    yield
    if protect.manager.active:
        protect.manager.stop(protect.manager.active["id"], True)


def packet(ip="192.0.2.1", dest="198.51.100.2", port=80):
    return (
        bytes(12)
        + b"\x08\x00"
        + b"\x45"
        + bytes(8)
        + b"\x06"
        + bytes(2)
        + socket.inet_aton(ip)
        + socket.inet_aton(dest)
        + struct.pack("!HH", 54000, port)
        + bytes(10)
        + b"PRIVATE"
    )


def test_header_only():
    source = socket.inet_aton("192.0.2.1")
    assert sensor.decode(packet(), {source}) == (socket.inet_aton("198.51.100.2"), "TCP", 80, False)
    assert sensor.decode(packet(), set()) is None
    for length in range(38):
        assert sensor.decode(packet()[:length], {source}) is None
    assert sensor.decode(packet(dest="224.0.0.5"), {source}) is None


class Fake:
    label = "Test adapter"
    mode = "packets"

    def __init__(self):
        self.once = True
        self.closed = False

    def read(self, emit):
        if self.once:
            self.once = False
            emit(socket.inet_aton("198.51.100.2"), "TCP", 80, False, 120)
            emit(socket.inet_aton("198.51.100.2"), "TCP", 80, True, 60)
        return 3

    def close(self):
        self.closed = True


def start(monkeypatch, device):
    monkeypatch.setattr(sensor, "open_device", lambda key: device)
    response = post("start", sensor="abc", consent=True, minutes=15)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_boundaries_and_session(monkeypatch):
    device = Fake()
    assert request("POST", BASE + "/start", json={}).status_code == 403
    assert post("start", sensor="abc", consent=False).status_code == 422
    assert post("start", sensor="not-a-device", consent=True).status_code == 422
    key = start(monkeypatch, device)
    assert post("start", sensor="abc", consent=True).status_code == 409
    assert post("stop", id="0" * 32).status_code == 409
    assert post("delete", id=key).status_code == 409
    out = post("stop", id=key).json()
    assert device.closed and out["count"] == 2 and out["dropped"] == 3
    assert out["groups"][0]["review"]
    assert "198.51.100.2" not in json.dumps(out)
    assert b"198.51.100.2" not in workspace.DB.read_bytes()
    result = pipeline.run(pipeline.Job(raw=out["raw"]))
    assert result["outcome"] == "Inconclusive" and "network" in result["brief"]["triggers"]
    assert request("GET", BASE + "/" + key).json()["raw"] == out["raw"]
    assert post("delete", id=key).status_code == 200
    assert request("GET", BASE + "/" + key).status_code == 404


def test_empty_and_discard(monkeypatch):
    device = Fake()
    device.once = False
    key = start(monkeypatch, device)
    out = post("stop", id=key).json()
    assert out["raw"] == "" and out["count"] == 0
    key = start(monkeypatch, Fake())
    assert post("discard", id=key).status_code == 200
    assert request("GET", BASE + "/" + key).status_code == 404


def test_denied(monkeypatch):
    def denied(key):
        raise PermissionError("private details")

    monkeypatch.setattr(sensor, "open_device", denied)
    response = post("start", sensor="abc", consent=True)
    assert response.status_code == 403 and "private" not in response.text


def test_demo():
    demo = post("demo").json()
    assert demo["mode"] == "demo" and demo["count"] == 25
    assert request("GET", BASE + "/" + demo["id"]).json()["raw"] == demo["raw"]
    assert not protect.manager.active


def analyze(key, **kwargs):
    lines = post("analyze", id=key, **kwargs).text.splitlines()
    return json.loads(lines[-1])


def test_ipv6_udp_vlan_and_fragments():
    src = socket.inet_pton(socket.AF_INET6, "2001:db8::1")
    dst = socket.inet_pton(socket.AF_INET6, "2001:db8::2")
    frame = (
        bytes(12)
        + b"\x81\x00\x00\x01\x86\xdd\x60"
        + bytes(5)
        + bytes([17, 64])
        + src
        + dst
        + struct.pack("!HH", 3456, 443)
    )
    assert sensor.decode(frame, {src}) == (dst, "UDP", 443, False)
    assert sensor.decode(frame, {dst}) == (src, "UDP", 3456, True)
    assert sensor.decode(frame, {src, dst}) is None
    frag = bytearray(packet())
    frag[20] = 32
    assert sensor.decode(bytes(frag), {socket.inet_aton("192.0.2.1")}) is None


def test_disconnected_checkpoint_recovered():
    state = protect.state_for("packets", "Test", 15)
    state["seconds"] = 15
    protect.save(state)
    row = protect.manager.listing()["sessions"][0]
    assert row["status"] == "interrupted" and row["seconds"] == 15
    assert analyze(row["id"])["status"] == 422
    answer = post("ask", id=state["id"], question="Am I safe?").json()
    assert "empty capture" in answer["answer"] and not answer["citations"]


def test_history_cap_and_scope(monkeypatch):
    monkeypatch.setattr(protect, "HISTORY", 2)
    first, second, third = [post("demo").json()["id"] for _ in range(3)]
    assert [s["id"] for s in protect.manager.listing()["sessions"]] == [third, second]
    assert request("GET", BASE + "/" + first).status_code == 404
    assert analyze(second, focus="missing")["status"] == 422
    assert analyze(second, raw="forged")["status"] == 422
    assert post("ask", id=first, question="hello").status_code == 404
    assert post("ask", question="a" * 501).status_code == 422
    assert (
        request(
            "POST",
            BASE + "/start",
            headers={**headers, "Origin": "http://elsewhere.invalid"},
            json={},
        ).status_code
        == 403
    )
    assert (
        request(
            "POST", BASE + "/start", headers={**headers, "Sec-Fetch-Site": "cross-site"}, json={}
        ).status_code
        == 403
    )


def test_review_high_volume_session(monkeypatch):
    class Many(Fake):
        def read(self, emit):
            if self.once:
                self.once = False
                for j in range(12):
                    emit(
                        bytes([192, 0, 2, j + 1]), "UDP", 443, False, 1000 if j != 7 else 11_000_000
                    )
            return 0

    monkeypatch.setattr(protect, "MAX_GROUPS", 10)
    key = start(monkeypatch, Many())
    session = post("stop", id=key).json()
    assert session["excluded"] == 2 and session["reviews"] == 1
    result = analyze(key)["result"]
    assert result["case"] == session["groups"][7]["case"]
    assert result["outcome"] == "Inconclusive"
    assert result["counts"] == {"Collect": 9, "Inspect": 1}
    response = post("ask", id=key, digest=result["digest"], question="What happened?").json()
    assert "High volume" in response["answer"] and response["citations"] == [
        session["groups"][7]["event"]
    ]
    assert "198.51." not in str(result)


def test_automatic_stop_and_sensor_failure(monkeypatch):
    class Step:
        def wait(self, _):
            return False

    for error in [False, True]:

        class TestDevice(Fake):
            def read(self, emit, *, fail=error):
                if fail:
                    raise OSError("private")
                return super().read(emit)

        device = TestDevice()
        doc = protect.state_for("packets", "Test", 5)
        ticks = iter([0, 301, 302])
        with monkeypatch.context() as m:
            from types import SimpleNamespace

            m.setattr(
                protect,
                "time",
                SimpleNamespace(monotonic=ticks.__next__, time=lambda at=doc["started"]: at),
            )
            protect.manager.sample(doc, device, [], Step())
        assert device.closed
        assert protect.manager.get(doc["id"])["status"] == ("interrupted" if error else "limit")


@pytest.mark.parametrize(
    ("phrase", "topic"),
    [
        ("What can Protect see?", "capture_scope"),
        ("what stays on this device?", "storage_privacy"),
        ("How do I start monitoring?", "start_monitoring"),
        ("show me an example", "simulation"),
        ("What happened?", "summary"),
        ("How do you know?", "evidence"),
        ("Explain simply", "simple"),
        ("What stages ran?", "technical"),
        ("What evidence is missing?", "missing_sources"),
        ("What rules matched?", "rules"),
        ("What should I do next?", "next_steps"),
        ("How many packets?", "traffic"),
        ("Write a poem about giraffes", "unknown"),
    ],
)
def test_assistant_intents(phrase, topic):
    from hellix import companion

    assert companion.classify(phrase) == topic


def test_report_bound_answers_and_fallback(monkeypatch):
    from hellix.harness import providers

    key = post("demo").json()["id"]
    result = analyze(key)["result"]
    assert len(result["ecosystem"]["matches"]) == 8

    def ask(question, provider="offline"):
        return post("ask", id=key, digest=result["digest"], provider=provider, question=question)

    assert "bank statement" in ask("Explain simply").json()["answer"]
    assert "Attempted" in ask("What if evidence was missing?").json()["answer"]
    assert "Blocked" in ask("Which transaction was blocked?").json()["answer"]
    assert ask("Show proof").json()["citations"] == ["E-100", "E-103", "E-105"]
    assert "8 local matches" in ask("What rules matched?").json()["answer"]
    monkeypatch.setenv("HELLIX_OLLAMA_MODEL", "simulation")

    def fake(cloud, options, kinds, task, timeout, question):
        assert not kinds and not cloud and "E-101" not in str(options)
        assert question == "How do you know?"
        return "evidence", 1

    monkeypatch.setattr(providers, "exchange", fake)
    assert ask("How do you know?", "ollama").json()["engine"] == "ollama"

    def fail(*_args):
        raise OSError("provider error")

    monkeypatch.setattr(providers, "exchange", fail)
    out = ask("How do you know?", "ollama").json()
    assert out["engine"] == "offline fallback" and "provider error" not in str(out)
    assert analyze(key, focus="HX-1039")["result"]["outcome"] == "Blocked"
    assert ask("What happened?").status_code == 409


def test_existing_workstation_launcher(monkeypatch):
    from hellix import launch

    opened = []
    monkeypatch.setattr(launch, "running", lambda: True)
    monkeypatch.setattr(launch.webbrowser, "open", opened.append)
    monkeypatch.setattr(launch.Path, "is_file", lambda _p: True)
    launch.main()
    launch.main(training=True)
    assert opened == ["http://127.0.0.1:8731/?v=0.25", "http://127.0.0.1:8731/?v=0.25#range"]
