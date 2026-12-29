import json

from hellix.capture import transactions
from hellix.engine import analyze
from hellix.ingest import parse


def test_zeek_keep_alive():
    rows = [
        {
            "ts": 1700000000,
            "uid": "Cabc",
            "trans_depth": i,
            "host": "example.test",
            "method": "GET",
            "uri": "/orders?token=secret",
            "status_code": 200,
        }
        for i in (1, 2)
    ]
    events = parse("\n".join(map(json.dumps, rows)))
    cases = analyze(events)["cases"]
    assert len(cases) == 2
    assert "secret" not in json.dumps(cases)
    assert all(c["verdict"] == "Inconclusive" for c in cases)


def test_eve_alert_and_http():
    base = {
        "timestamp": "2026-09-05T01:01:01.000000+0000",
        "flow_id": 8,
        "tx_id": 0,
        "dest_ip": "192.0.2.1",
    }
    rows = [
        dict(base, event_type="http", http={"url": "/", "status": 200}),
        dict(base, event_type="alert", alert={"signature": "Policy match"}),
    ]
    cases = analyze(parse("\n".join(map(json.dumps, rows))))["cases"]
    assert len(cases) == 1 and cases[0]["verdict"] == "Attempted"


def test_capture_join_by_frame():
    rows = [
        ["1", "1700000000", "0", "192.0.2.2", "GET", "/first?private=yes", "", ""],
        ["2", "1700000001", "0", "192.0.2.2", "GET", "/next", "", ""],
        ["3", "1700000002", "0", "", "", "", "200", "2"],
        ["4", "1700000003", "0", "", "", "", "403", "1"],
    ]
    events = list(transactions(rows, "demo"))
    assert events[-1].transaction == events[0].transaction
    assert events[-2].transaction == events[1].transaction
    assert events[0].transaction != events[1].transaction
    assert "private" not in events[0].detail
