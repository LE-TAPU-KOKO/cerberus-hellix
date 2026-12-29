import base64
import json
from datetime import timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from pydantic import ValidationError

from hellix.api import context_demo, investigate
from hellix.collector import attest, sign_context
from hellix.context import annotate, assess, contributions, verify
from hellix.ingest import parse
from hellix.schema import DeviceAssertion, DirectoryAssertion, Event
from hellix.trust import Registry, registry


def record(**changes):
    keys = {name: Ed25519PrivateKey.generate() for name in ("Directory", "Device", "Authorization")}
    registry = Registry(
        {
            k: {
                "domain": k,
                "source": k,
                "service": "team",
                "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
            }
            for k, key in keys.items()
        }
    )

    def create(i=1, person="user", delay=0, **device):
        e = Event(
            id=f"c{i}",
            trace=f"t{i}",
            transaction=f"x{i}",
            at="2026-01-10T12:00:00Z",
            service="team",
            principal=person,
            origin="work",
            operation="login",
            kind="allow",
            detail="signed login",
        )
        e = e.model_copy(update={"at": e.at + timedelta(seconds=delay)})
        times = {
            "issued": e.at - timedelta(seconds=2),
            "observed": e.at - timedelta(seconds=4),
            "expires": e.at + timedelta(seconds=60),
        }
        directory = DirectoryAssertion(
            issuer="Directory",
            created=e.at - timedelta(days=200),
            privileged=True,
            factor="strong",
            **times,
        )
        v = DeviceAssertion(
            **{**times, "issuer": "Device", "binding": "match", **changes, **device}
        )
        out = e.model_copy(
            update={
                "directory": sign_context(e, directory, keys["Directory"].sign),
                "device": sign_context(e, v, keys["Device"].sign),
            }
        )
        return attest(out, "Authorization", keys["Authorization"].sign)

    return create, registry


def test_signed_replay():
    report = investigate(context_demo().encode(), False, True)
    first, stale, shared, new = report["cases"]
    assert first["graph"]["context"]["C-1"]["points"] == 0
    assert stale["graph"]["context"]["C-2"]["device"] == "stale"
    assert "points" not in stale["graph"]["context"]["C-2"]
    assert shared["graph"]["context"]["C-3"]["others"] == 1
    assert new["graph"]["context"]["C-4"]["points"] == 3
    assert new["verdict"] == "Inconclusive"
    with pytest.raises(HTTPException):
        investigate(context_demo().replace("nora", "jo").encode(), False, True)
    assert not investigate(context_demo().encode(), False)["behavior"]["steps"]


@pytest.mark.parametrize(
    "field", ["trace", "id", "principal", "origin", "transaction", "operation", "service"]
)
def test_assertion_cannot_move(field):
    make, trust = record()
    r = make()
    assert assess(r, trust)["state"] == "verified"
    changed = r.model_copy(update={field: "other"})
    assert verify(changed, r.device, trust) != "verified"
    assert verify(changed, r.directory, trust) != "verified"


def test_timing_and_coverage():
    make, trust = record()
    t = make().at
    for kwargs in [
        {"issued": t},
        {"expires": t},
        {"observed": t},
        {"observed": t - timedelta(seconds=301)},
    ]:
        assert assess(make(**kwargs), trust)["state"] == "incomplete"
    assert assess(make(binding="unknown"), trust)["state"] == "unknown device posture"
    assert assess(make(observed=t - timedelta(seconds=300)), trust)["state"] == "verified"
    with pytest.raises(ValidationError):
        make(compliant="false")
    assert contributions(age=0, precise=False)[0] == {"Account at most one day old": 1}


def test_independence_and_altered_payload():
    make, trust = record()
    r = make()
    bad = r.device.model_copy(update={"managed": True})
    assert verify(r, bad, trust) == "invalid binding or signature"
    assert trust.verify(r.model_copy(update={"device": bad})) == "invalid signature"
    pin, key = trust.pins["Device"]
    trust.pins["Device"] = (pin.model_copy(update={"domain": "Directory"}), key)
    assert assess(r, trust)["state"] == "shared trust domain"
    trust.pins["Device"] = (pin.model_copy(update={"source": "Directory"}), key)
    assert assess(r, trust)["device"] == "wrong scope"


def test_causal_shared_device_and_abstention():
    make, trust = record()
    rows = [
        make(),
        make(2, "b"),
        make(3, "c", 1, issued=make().at + timedelta(seconds=1)),
        make(4, "user", 2),
    ]
    views = [{"id": r.transaction, "graph": {"inductive": {}}} for r in rows]
    annotate(rows[::-1], views, trust)
    a, b, c, d = [v["graph"]["context"][r.id] for v, r in zip(views, rows, strict=True)]
    assert a["others"] == b["others"] == 0
    assert c["first"] and "points" not in c
    assert not d["first"] and d["others"] == 1


def test_frozen_external_report():
    root = Path(__file__).resolve().parents[1] / "docs"
    data = json.loads((root / "context-results.json").read_text())
    assert "first" not in data["login"]["slices"]
    for s in data["iam"]["slices"].values():
        assert all(m["marked"] is None and m["ap"] is None for m in s["models"].values())
    assert all(
        m["flags"] <= m["scored"] <= m["n"]
        for x in data.values()
        for s in x["slices"].values()
        for m in s["models"].values()
    )
    assert json.loads((root / "context-transfer.json").read_text())["model"]["weights"][-3:] == [
        0,
        0,
        0,
    ]


def test_field_evaluation_includes_misses():
    pytest.importorskip("sklearn")
    from hellix import inductive as g
    from lab.signed_replay import evaluate, replay

    if not g.load():
        pytest.skip("Generate graph weights to run field replay")
    batch = list(replay(parse(context_demo()), registry(True)))
    labels = {key: int(key == "C-2") for key, _, _ in batch}
    report = evaluate(batch, labels)
    assert report["first"]["hybrid"]["recall"] == 0
    assert report["first"]["hybrid"]["scored"] == 3
    labels.pop("C-2")
    with pytest.raises(ValueError):
        evaluate(batch, labels)
