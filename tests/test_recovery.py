import asyncio
import json
from datetime import timedelta

import httpx
import pytest
from cryptography.exceptions import InvalidSignature
from fastapi import HTTPException

from hellix import recovery as rec
from hellix.api import app, investigate, recovery_demo
from hellix.recover import scan
from hellix.schema import Event
from hellix.trust import ROOT, Registry
from lab.recovery_public import reconcile, unique_set

SITE = "harbor.demo"
BASE = ROOT / "bench/recovery"
LOG = ROOT / "bench/recovery-log.jsonl"
RAW = recovery_demo().encode()


def pins():
    return json.loads((ROOT / "bench/recovery-collectors.json").read_text())


def field(index, raw=RAW, reads=3, unanimous=False):
    return scan(
        SITE, Registry(pins()), raw, f"Y-A-Y-{index}-1", reads, unanimous, base=BASE, archive=LOG
    )


def test_empty_delivery_recovers_a_real_signed_action():
    view, copies = field(6, b"")
    assert view["window"]["missing_actions"] == 7
    assert len(view["items"]) == 9
    assert view["items"][6]["state"] == "outside both records"
    check = view["check"]
    assert (check["decision"], check["original"], check["reads"]) == ("undecided", "STEP-Y-6-1", 2)
    original = Event.model_validate(copies["authorization"])
    assert Registry(pins()).verify(original) == "verified"
    assert all(s["digest"] == rec.commit(original) for s in check["steps"])
    assert field(7, b"")[0]["check"]["reads"] == 0
    assert field(0, b"")[0]["check"]["original"] is None
    assert not field(6, b"", 0)[1]


def test_archive_and_external_reads_stay_separate():
    view, copies = field(0, reads=0)
    check = view["check"]
    assert check["archive_recovered"] == ["registry-D", "registry-E"]
    assert sorted(r["issuer"] for r in copies["reports"]) == check["archive_recovered"]
    assert check["decision"] == "undecided" and check["reads"] == 0
    assert field(0, reads=1)[0]["check"]["decision"] == "undecided"
    for strict, n in [(False, 2), (True, 3)]:
        result = field(0, unanimous=strict)[0]["check"]
        assert result["decision"] == "review" and result["reads"] == n
    assert field(3, unanimous=True)[0]["check"]["decision"] == "undecided"
    assert field(3)[0]["check"]["decision"] == "review"


@pytest.mark.parametrize(
    "i,expected",
    [(1, "review"), (2, "supported"), (4, "undecided"), (5, "supported"), (8, "undecided")],
)
def test_prior_preserved_and_results_agree(i, expected):
    key = f"Y-A-Y-{i}-1"
    data = investigate(RAW, False, True, target=(SITE, key), reads=3)
    row = next(i for case in data["cases"] for i in case.get("intent", []) if i["id"] == key)
    r = data["recovery"][0]["check"]
    assert r["prior"] == row["transparency"]["decision"]
    assert r["decision"] == expected
    assert field(i)[0]["check"] == r


def test_discovery_reads_no_observations(monkeypatch):
    load = rec.load
    opened = []

    def track(path, model, limit):
        if model == rec.Observation:
            opened.append(path)
            raise OSError()
        return load(path, model, limit)

    monkeypatch.setattr(rec, "load", track)
    assert "check" not in investigate(RAW, False, True)["recovery"][0]
    assert not opened
    check = field(2)[0]["check"]
    assert check["decision"] == "undecided"
    assert len(opened) == check["reads"] and 0 < len(opened) <= 3


def test_missing_receipt_or_window_never_clears():
    lines = RAW.splitlines()
    assert field(2, b"\n".join(lines[4:]))[0]["check"]["decision"] == "undecided"
    assert field(2, b"\n".join(lines[:11] + lines[12:]))[0]["check"]["decision"] == "undecided"


def test_manifest_signature_pin_and_independence():
    config = pins()
    role = rec.ROLES[0]
    data, _ = rec.catalogs(SITE, Registry(config), BASE)[role]
    with pytest.raises(ValueError):
        rec.authenticate(data, "another.service", role, Registry(config))
    altered = data.model_copy(update={"entries": data.entries[:-1]})
    with pytest.raises(ValueError):
        rec.authenticate(altered, SITE, role, Registry(config))
    config[role]["log_head"] = rec.commit(altered)
    with pytest.raises(InvalidSignature):
        rec.authenticate(altered, SITE, role, Registry(config))
    config[role]["roots"] = [config["archive"]["domain"]]
    with pytest.raises(ValueError):
        rec.catalogs(SITE, Registry(config), BASE)


def test_wrong_binding_time_and_proof_commitment():
    trust = Registry(pins())
    books = rec.catalogs(SITE, trust, BASE)
    m, items = books[rec.ROLES[0]]
    key = "Y-A-Y-6-1"
    p = items[key]
    proof = rec.load(BASE / (p.reference + ".json"), rec.Observation, 400000)
    with pytest.raises(ValueError):
        rec.read_evidence(m, p, lambda _: proof.model_copy(update={"complete": False}), trust)
    for change in (
        {"issuer": rec.ROLES[1]},
        {"observed": p.at - timedelta(seconds=1)},
        {"original": proof.original.model_copy(update={"signature": None})},
    ):
        wrong = proof.model_copy(update=change)
        altered = p.model_copy(update={"reference": rec.commit(wrong)})
        with pytest.raises(ValueError):
            rec.read_evidence(m, altered, lambda _, wrong=wrong: wrong, trust)
    items[key] = p.model_copy(update={"at": p.at + timedelta(seconds=1)})
    assert rec.discover(SITE, books, {}, {})[6]["state"] == "binding conflict"


def test_reject_inconsistent_signed_copies():
    pytest.importorskip("sklearn")
    from lab.recovery_signed import login, scenario, setup, snapshot

    keys, config = setup(SITE)
    original, sent = scenario(
        login(SITE, keys, 0), keys, config, "omission", (0, 1), "delivery", prefix="Y"
    )
    e = original[2]
    trust, books, proofs = snapshot(keys, config, [(e, [True] * 3, {0: e, 1: sent[2]})])
    (item,) = rec.discover(SITE, books, {}, {})
    artifacts = {}
    result = rec.verify(
        item, books, proofs.__getitem__, trust, None, None, None, None, artifacts=artifacts
    )
    assert result["reason"] == "conflicting signed copies" and not artifacts
    assert result["original"] is None and result["decision"] == "undecided"


def test_api_boundaries():
    async def post(query):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as client:
            return await client.post("/api/investigate?" + query, content=RAW)

    for query in (
        "reads=1",
        "reads=-1",
        "lookup_service=x",
        "reads=4&lookup_service=x&lookup_action=y",
        "lab=true&lookup_service=x&lookup_action=y",
    ):
        assert asyncio.run(post(query)).status_code == 422
    with pytest.raises(HTTPException):
        investigate(RAW.replace(b"registry-A", b"registry-X"), False, True)
    with pytest.raises(ValueError):
        field(3, reads=4)


def test_reconciliation_ambiguity_credit_and_limit():
    pool = [(100, "vendor", "a"), (130, "vendor", "b"), (-30, "vendor", "c")]
    assert unique_set(pool, 100, 5) is None
    assert unique_set(pool[1:], 100, 5) == ("vendor", ("b", "c"))
    assert unique_set([(1, "v", str(i)) for i in range(50)], 1, 5) is None
    stats, pairs = reconcile(
        {"a": [(1, "a"), (2, "b")], "b": [(1, "c")]}, {"a": [(1, "d")], "b": [(15, "e"), (16, "f")]}
    )
    assert pairs == [("c", "e")]
    assert stats["no_outgoing"] == 1 and stats["ambiguous"] == 2
