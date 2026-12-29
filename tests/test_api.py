import asyncio

import httpx

from hellix.api import MAX_BYTES, app
from lab.evaluate import evaluate


def request(method, url, **kwargs):
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(run())


path = "/api/investigate"
headers = {"Content-Type": "application/x-ndjson"}


def test_smoke():
    raw = request("GET", "/api/demo").content
    response = request("POST", path + "?sample=true", content=raw, headers=headers)
    assert response.status_code == 200
    assert len(response.json()["cases"]) == 8
    matrix = request("POST", path + "?lab=true&sample=true", content=raw, headers=headers).json()
    assert matrix["digest"] == response.json()["digest"]
    assert matrix["trials"][-1]["counts"]["Impact confirmed"] == 0
    assert matrix["trials"][-1]["absent"] == 1
    runs = evaluate()["runs"]
    assert not runs[0]["changed"] and not runs[0]["absent"]
    for bench, trial in zip(runs, matrix["trials"], strict=True):
        assert (bench["changed"], bench["absent"]) == (trial["changed"], trial["absent"])
    assert not any(r["unsupported"] or r["missing_citations"] for r in runs)


def test_local_boundary():
    assert (
        request("POST", path, headers={**headers, "Origin": "https://example.org"}).status_code
        == 403
    )
    assert request("POST", path).status_code == 415
    assert request("POST", path, headers=headers, content=b"a" * (MAX_BYTES + 1)).status_code == 413
    response = request("POST", path, headers=headers, content=b"secret")
    assert response.status_code == 422 and "secret" not in response.text


def test_sample_isolation_and_replay():
    raw = request("GET", "/api/demo").content
    trial = request("POST", path, content=raw, headers=headers).json()
    assert all(c["verdict"] != "Impact confirmed" for c in trial["cases"])
    first = b"\n".join(raw.splitlines()[:6])
    edited = first.replace(b"payments.api", b"payments.changed")
    assert (
        request("POST", path + "?sample=true", content=edited, headers=headers).status_code == 422
    )
    report = request(
        "POST", path + "?sample=true&agent=true", content=first, headers=headers
    ).json()
    assert report["outcome"] == "Impact confirmed"
    assert request("POST", path + "?agent=true", content=raw, headers=headers).status_code == 422


def test_collector_roundtrip_in_local_profile(tmp_path, monkeypatch):
    import base64
    import json

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from hellix import trust
    from hellix.collector import attest
    from hellix.schema import Event

    monkeypatch.setattr(trust, "ROOT", tmp_path)
    (tmp_path / ".hellix").mkdir()
    collectors = {}
    events = []
    for index, kind in enumerate(("deny", "action", "effect")):
        row = Event(
            id=f"id-{index}",
            at=f"2026-01-01T04:00:0{index}Z",
            transaction="order-17",
            service="orders.api",
            trace="operation-17",
            principal="member-3",
            operation="modify",
            resource="order-42",
            change_id="change-24",
            detail="Local integration fixture",
            kind=kind,
        )
        key = Ed25519PrivateKey.generate()
        issuer = f"collector-{index}"
        collectors[issuer] = {
            "source": row.source,
            "service": row.service,
            "domain": f"domain-{index}",
            "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode("ascii"),
        }
        events.append(attest(row, issuer, key.sign))
    raw = "\n".join(e.model_dump_json() for e in reversed(events))
    assert (
        request("POST", path, content=raw, headers=headers).json()["cases"][0]["verdict"]
        == "Impact suspected"
    )
    pins = tmp_path / ".hellix" / "collectors.json"
    pins.write_text(json.dumps(collectors))
    report = request("POST", path, content=raw, headers=headers).json()
    case = report["cases"][0]
    assert case["verdict"] == "Impact confirmed"
    assert case["verification"]["profile"] == "local"
    assert all(case["verification"]["checks"].values())
    replay = "\n".join(
        json.dumps({k: v for k, v in e.items() if k != "source"}) for e in case["events"]
    )
    agent = request("POST", path + "?agent=true", content=replay, headers=headers).json()
    assert agent["outcome"] == case["verdict"] and agent["citations"] == case["support"]
    del collectors["collector-2"]
    pins.write_text(json.dumps(collectors))
    after = request("POST", path + "?agent=true", content=replay, headers=headers).json()
    assert after["outcome"] == "Impact suspected"
