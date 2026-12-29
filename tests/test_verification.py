import base64
from datetime import timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.engine import analyze, decide
from hellix.ingest import parse
from hellix.trust import Registry, message, registry


def fixtures():
    return parse(Path("bench/demo.jsonl").read_text(encoding="utf8"))


def chain():
    return [e for e in fixtures() if e.id in {"E-100", "E-103", "E-105"}]


def signed(events, *, shared=False):
    config = {}
    result = []
    for e in events:
        key = Ed25519PrivateKey.generate()
        issuer = "test-" + e.id
        config[issuer] = {
            "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
            "service": e.service,
            "source": e.source,
            "domain": "one" if shared else e.source,
        }
        entry = e.model_copy(update={"issuer": issuer, "signature": None})
        signature = base64.b64encode(key.sign(message(entry))).decode()
        result.append(entry.model_copy(update={"signature": signature}))
    return result, Registry(config)


def test_real_independent_keys_and_scope():
    records, pins = signed(chain())
    assert decide(records, pins)["verdict"] == "Impact confirmed"
    assert decide(records, Registry({}))["verdict"] == "Impact suspected"
    assert decide(*signed(chain(), shared=True))["verdict"] == "Inconclusive"
    for i, e in enumerate(records):
        modified = records.copy()
        modified[i] = e.model_copy(update={"detail": "unverified edit"})
        assert decide(modified, pins)["verdict"] == "Inconclusive"
        assert pins.verify(e.model_copy(update={"service": "other"})) == "wrong scope"


@pytest.mark.parametrize("field", ["trace", "change_id", "operation", "principal", "resource"])
def test_binding_mandatory(field):
    for value in (None, "other"):
        d, a, e = chain()
        records, pins = signed([d, a, e.model_copy(update={field: value})])
        assert decide(records, pins)["verdict"] != "Impact confirmed"


def test_untrusted_dispositions_cannot_close_cases():
    data = fixtures()
    local = analyze(data, trust=Registry({}))
    assert not any(
        c["verdict"] in ("Benign", "Blocked", "Impact confirmed") for c in local["cases"]
    )
    assert all(c["verification"]["profile"] == "local" for c in local["cases"])
    assert registry(True).verify(chain()[0]) == "verified"


def test_stale_and_conflicting_policy():
    d, a, e = chain()
    assert (
        decide(*signed([d, a, e.model_copy(update={"at": e.at + timedelta(minutes=7)})]))["verdict"]
        == "Inconclusive"
    )
    assert (
        decide(*signed([d, d.model_copy(update={"id": "ok", "kind": "allow"}), a, e]))["verdict"]
        == "Inconclusive"
    )


def test_collectors_can_sign_and_serialize():
    from hellix.collector import attest
    from hellix.schema import Event

    key = Ed25519PrivateKey.generate()
    unsigned = chain()[0].model_copy(update={"issuer": None, "signature": None})
    original = attest(unsigned, "authz", key.sign)
    config = {
        "authz": {
            "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
            "domain": "policy",
            "source": "Authorization",
            "service": original.service,
        }
    }
    assert (
        Registry(config).verify(Event.model_validate_json(original.model_dump_json())) == "verified"
    )
    with pytest.raises(ValueError):
        attest(original, "authz", key.sign)
    with pytest.raises(ValueError):
        Registry({**config, "also": config["authz"]})
