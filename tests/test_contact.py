import json
from datetime import timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException

from hellix.api import contact_demo, investigate
from hellix.collector import attest
from hellix.contact import assess, decide, replay
from hellix.ingest import parse
from hellix.trust import Registry, registry


def test_signed_fixture_integration_and_demo_boundary():
    raw = contact_demo().encode()
    report = investigate(raw, False, True)
    rows = [next(iter(c["graph"]["context"].values()))["contact"] for c in report["cases"]]
    assert [r["decision"] for r in rows] == [
        "supported",
        "supported",
        "undecided",
        "undecided",
        "review",
    ]
    assert rows[1]["path"] == ["operator-2", "operations", "workstation-2"]
    assert rows[2]["recent_recovery"] and rows[4]["timeline"][-1]["action"] == "revoke"
    assert all(c["verdict"] == "Inconclusive" for c in report["cases"])
    with pytest.raises(HTTPException):
        investigate(raw.replace(b"operator-1", b"operator-7"), False, True)
    assert not list(replay(parse(contact_demo()), Registry({})))
    assert len(list(replay(parse(contact_demo()), registry(True)))) == 5


@pytest.fixture
def make():
    pytest.importorskip("sklearn")
    from lab.contact_signed import collectors, signed

    keys, pins = collectors("facility")
    key = Ed25519PrivateKey.generate()

    def create(idx=1, case="direct", device=key, **kwargs):
        return signed("facility", keys, device, idx, case, **kwargs)

    return create, keys, pins


@pytest.mark.parametrize(
    ("variant", "expected"),
    [
        ("direct", "supported"),
        ("team", "supported"),
        ("onboard", "supported"),
        ("expired", "undecided"),
        ("recovery", "undecided"),
        ("unassigned", "review"),
        ("revoked", "review"),
        ("absent", "review"),
        ("failed", "review"),
        ("stale", "undecided"),
        ("partial", "undecided"),
    ],
)
def test_first_contact_policy(make, variant, expected):
    create, _, pins = make
    e = create(case=variant)
    row = assess(e, Registry(pins))
    assert decide(row)["decision"] == expected
    if variant == "revoked":
        assert decide(row, "proof")["decision"] == "undecided"
        assert decide(row, "enrollment")["decision"] == "review"
    if variant == "absent":
        assert row["relationship"] == "absent" and not row["timeline"]


@pytest.mark.parametrize(
    "issue",
    [
        "signature",
        "proof",
        "asset",
        "fingerprint",
        "future",
        "unknown",
        "order",
        "expired",
        "incomplete",
        "unrelated",
        "missing",
        "scope",
        "shared",
        "alias",
        "time",
        "swapped",
    ],
)
def test_no_trust_from_incomplete_or_inconsistent_evidence(make, issue):
    create, keys, pins = make

    def mutate(c):
        def patch(k, **changes):
            c[k] = c[k].model_copy(update=changes)

        if issue == "proof":
            patch("provenance", proof="x" * 88)
        if issue == "asset":
            patch("enrollment", asset="other")
        if issue == "fingerprint":
            patch("relationships", fingerprint="0" * 64)
        if issue == "future":
            a = c["enrollment"]
            patch("enrollment", history=(a.history[0].model_copy(update={"at": a.issued}),))
        if issue == "unknown":
            patch("provenance", appraisal="unknown")
        if issue == "order":
            patch("enrollment", history=c["enrollment"].history[::-1])
        if issue == "expired":
            g = c["relationships"]
            patch("relationships", edges=(g.edges[0].model_copy(update={"end": g.issued}),))
        if issue == "incomplete":
            patch("enrollment", complete=False)
        if issue == "unrelated":
            g = c["relationships"]
            patch(
                "relationships",
                edges=(g.edges[0], g.edges[1].model_copy(update={"subject": "somewhere"})),
            )
        if issue == "missing":
            del c["relationships"]

    if issue == "scope":
        pins["FC-Relationships"]["source"] = "Other"
    if issue == "shared":
        pins["FC-Enrollment"]["domain"] = "FC-Authorization"
    e = create(case="team" if issue == "unrelated" else "direct", mutate=mutate)
    if issue == "alias":
        e = create(device=keys["FC-Authorization"])
    if issue in ("time", "swapped", "signature"):
        if issue == "time":
            delta = {"at": e.at + timedelta(seconds=1)}
        elif issue == "swapped":
            delta = {"relationships": create(idx=2).relationships}
        else:
            delta = {"provenance": e.provenance.model_copy(update={"signature": None})}
        e = attest(
            e.model_copy(update={**delta, "issuer": None, "signature": None}),
            "FC-Authorization",
            keys["FC-Authorization"].sign,
        )
    assert decide(assess(e, Registry(pins)))["decision"] == "undecided"


def test_non_reuse_and_history_rollback(make):
    create, _, pins = make
    a = create(user="sam", asset="PC", case="revoked")
    b = create(idx=2, user="sam", asset="PC", nonce=a.provenance.challenge)
    c = create(idx=3, user="sam", asset="PC")
    rows = [decide(r) for _, r in replay([c, b, a], Registry(pins))]
    assert [r["first"] for r in rows] == [True, False, False]
    assert [r["reason"] for r in rows] == [
        "enrollment revoked",
        "repeated challenge",
        "conflicting enrollment history",
    ]
    assert next(iter(replay([c], Registry(pins))))[1]["first"]


def test_same_second_is_order_independent(make):
    create, keys, pins = make
    from hellix.collector import sign_context
    from hellix.contact import proof_message
    from lab.contact_signed import b64

    key = Ed25519PrivateKey.generate()
    a = create(device=key)
    b = a.model_copy(update={"id": "other", "signature": None, "issuer": None})
    claims = {}
    for name in ("provenance", "enrollment", "relationships"):
        claim = getattr(b, name).model_copy(update={"signature": None})
        if name == "provenance":
            claim = claim.model_copy(
                update={"proof": b64(key.sign(proof_message(b, claim.asset, claim.challenge)))}
            )
        claims[name] = sign_context(b, claim, keys[claim.issuer].sign)
    b = attest(b.model_copy(update=claims), "FC-Authorization", keys["FC-Authorization"].sign)
    for pair in ([a, b], [b, a]):
        assert all(
            r["first"] and r["reason"] == "repeated challenge"
            for e, r in replay(pair, Registry(pins))
        )


def test_field_labels_and_bounded_oracle(make):
    from lab.contact_signed import ceiling, evaluate

    create, _, pins = make
    events = [create(idx=i, case="team") for i in range(3)]
    labels = {e.id: int(i == 0) for i, e in enumerate(events)}
    r = evaluate(events, Registry(pins), labels)["first"]
    assert r["full"]["supported_marks"] == 1
    assert r["oracle"]["optimistic_recall"] == pytest.approx(0.01)
    assert ceiling([{"binding": "a"}, {"binding": "b"}], [1, 0])["optimistic_recall"] == 1
    assert ceiling([{}], [1]) is None
    with pytest.raises(ValueError):
        evaluate(events, Registry(pins), {})
    with pytest.raises(ValueError):
        evaluate(events, Registry({}), labels)
    with pytest.raises(ValueError):
        evaluate(events + [events[0]], Registry(pins), labels)


def test_contact_reports_stay_separate():
    from pathlib import Path

    docs = Path(__file__).resolve().parents[1] / "docs"
    public = json.loads((docs / "contact-public.json").read_text())
    assert public["manager"]["proxy"]["first"]["scored"] == 0
    assert public["directory"]["prior_first"] == 3
    reports = json.loads((docs / "contact-signed.json").read_text())
    assert len(reports) == 4
    for run in reports.values():
        r = run["first"]["full"]
        assert r["marked"] == r["supported_marks"] + r["undecided_marks"] + r["tp"]
        assert r["n"] == r["scored"] + r["undecided"]


def test_device_callback_and_append_only_history(make):
    from hellix.collector import device_proof

    create, _, pins = make
    e = create(user="sam", asset="PC")
    unsigned = e.model_copy(update={"signature": None, "issuer": None})
    with pytest.raises(ValueError):
        device_proof(unsigned, "PC", "not-a-challenge", lambda _: b"")
    with pytest.raises(ValueError):
        device_proof(unsigned, "PC", "0" * 64, lambda _: b"")

    def extend(c):
        a = c["enrollment"]
        new = a.history[0].model_copy(update={"at": a.observed, "action": "revoke"})
        c["enrollment"] = a.model_copy(update={"history": (*e.enrollment.history, new)})

    later = create(idx=2, user="sam", asset="PC", mutate=extend)
    observed = [decide(r) for _, r in replay([later, e], Registry(pins))]
    assert observed[0]["decision"] == "supported" and observed[1]["decision"] == "review"
    assert observed[1]["reason"] == "enrollment revoked"


def test_enrollment_ablation_works_without_graph(make):
    create, _, pins = make
    e = create(case="revoked", mutate=lambda claims: claims.pop("relationships"))
    row = assess(e, Registry(pins))
    assert decide(row, "enrollment")["decision"] == "review"
    assert decide(row)["decision"] == "undecided"
