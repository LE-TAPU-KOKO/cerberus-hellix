import base64
import json
from dataclasses import replace
from datetime import timedelta

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix import calibration as cal
from hellix import recovery as rec
from hellix import resolution as res
from hellix import transparency as log
from hellix.api import investigate, recovery_demo
from hellix.ingest import parse
from hellix.recover import scan
from hellix.trust import ROOT, Registry

BASE = ROOT / "bench/recovery"
ARCHIVE = ROOT / "bench/recovery-log.jsonl"
SITE = "harbor.demo"
RAW = recovery_demo().encode()


@pytest.fixture
def inputs():
    trust = Registry(json.loads((ROOT / "bench/recovery-collectors.json").read_text()))
    pin = rec.load(BASE / "reserve-pin.json", res.Anchor, 16000)
    prior = rec.load(BASE / "reviewers.json", res.Anchor, 16000)
    book = rec.load(BASE / "reserve.json", res.Book, 4000000)
    event = parse(RAW.decode())[2]
    return res.validate(book, pin, prior, trust), prior, trust, event


def test_bounds_and_grid():
    assert cal.upper(0, 0) == 1 and cal.upper(12, 11) == 1
    with pytest.raises(ValueError):
        cal.upper(4097, 0)
    records = [(True, 95, True)] * 300 + [(True, 50, False)] * 100 + [(None, 100, True)] * 100
    p = cal.calibrate(records)
    assert p["rules"]["review"]["chosen"]["threshold"] == 70
    assert cal.decide(p, True, 70)[0] == "review"
    for a, s in ((None, 100), (True, 69), (False, 100)):
        assert cal.decide(p, a, s)[0] == "undecided"
    assert not cal.Monitor(cal.calibrate(records[:32])).enabled()
    with pytest.raises(ValueError):
        cal.calibrate(records * 9)


@pytest.mark.parametrize("n,k", [(100, 0), (319, 43), (4096, 122), (4096, 4001)])
def test_upper_reference(n, k):
    stats = pytest.importorskip("scipy.stats")
    assert cal.upper(n, k) == pytest.approx(
        stats.beta.ppf(1 - cal.ALPHA, k + 2, n - k - 1), abs=1e-11
    )


def test_alarm_is_directional_sticky_and_delayed(inputs):
    panel, *_ = inputs
    m = panel.monitor
    for _ in range(400):
        m.update(None, 90, True)
        m.update(True, 90, True)
    assert m.assess(True, 90)[0] == "review"
    for _ in range(24):
        m.update(True, 90, False)
    for _ in range(300):
        m.update(True, 90, True)
    assert m.assess(True, 90) == ("undecided", "reserve error alarm")
    assert m.assess(False, 90)[0] == "supported" and m.enabled()
    assert m.state["supported"]["audited"] == 0
    for _ in range(6):
        m.update(False, 90, True)
    assert not m.enabled()


def test_anchors_and_independent_roots(inputs):
    p, prior, t, _ = inputs
    for change in (
        {"revision": "other"},
        {"seals": p.book.seals[::-1]},
        {"service": "other"},
        {"records": p.book.records[1:]},
    ):
        with pytest.raises((ValueError, InvalidSignature)):
            res.validate(p.book.model_copy(update=change), p.pin, prior, t)
    first, second = p.pin.reviewers
    for change in (
        {"domain": p.book.witnesses[0].domain},
        {"roots": (prior.reviewers[0].domain,)},
        {"public_key": first.public_key},
        {"roots": (t.pins[rec.ROLES[0]][0].domain,)},
    ):
        pin = p.pin.model_copy(update={"reviewers": (first, second.model_copy(update=change))})
        with pytest.raises(ValueError, match="overlaps"):
            res.validate(p.book, pin, prior, t)


def reseal(p, prior, trust, **changes):
    keys = [Ed25519PrivateKey.generate() for _ in range(2)]
    reviewers = tuple(
        r.model_copy(
            update={"public_key": base64.b64encode(k.public_key().public_bytes_raw()).decode()}
        )
        for r, k in zip(p.pin.reviewers, keys, strict=True)
    )
    signed = res.sign_book(
        p.book.model_copy(update={**changes, "seals": ()}), [k.sign for k in keys]
    )
    pin = p.pin.model_copy(update={"head": res.head(signed), "reviewers": reviewers})
    return res.validate(signed, pin, prior, trust)


def test_signed_but_invalid_history_and_valid_monitor_snapshot(inputs):
    p, prior, t, _ = inputs
    r = p.book.records
    for update in (
        {"records": r[::-1]},
        {"records": r + r[-1:]},
        {"roster": "0" * 64},
        {"checks": r[-1:]},
        {"records": (r[0].model_copy(update={"resolved": p.book.issued - timedelta(days=91)}),)},
        {"records": (r[0].model_copy(update={"resolved": p.book.issued + timedelta(seconds=1)}),)},
        {"records": (r[0], r[1].model_copy(update={"scope": r[0].scope}))},
    ):
        with pytest.raises(ValueError):
            reseal(p, prior, t, **update)
    checked = reseal(
        p,
        prior,
        t,
        records=r[:-8],
        checks=tuple(x.model_copy(update={"agreed": False, "conflict": True}) for x in r[-8:]),
    )
    assert checked.monitor.state["supported"]["stopped"]
    assert not checked.monitor.state["review"]["stopped"]


def test_report_binding_and_integrity(inputs):
    p, _, _, e = inputs
    r = rec.load(BASE / (log.scope(e) + "-Ownership.json"), res.Report, 400000)
    assert res.read(p, e, 0, r)[0]
    for change in (
        {"head": "0" * 64},
        {"slot": "Assurance"},
        {"service": "other"},
        {"authorization": "other"},
        {"scope": "0" * 64},
        {"observed": e.at - timedelta(seconds=1)},
        {"observed": e.at + timedelta(hours=25)},
    ):
        with pytest.raises(ValueError, match="binding"):
            res.read(p, e, 0, r.model_copy(update=change))
    with pytest.raises(InvalidSignature):
        res.read(p, e, 0, r.model_copy(update={"score": 91}))


def test_no_reads_on_overlap_or_expiry(inputs):
    p, _, _, e = inputs
    for panel in (
        replace(p, ids={e.id}),
        replace(p, scopes={log.scope(e)}),
        replace(p, book=p.book.model_copy(update={"issued": e.at})),
        replace(p, book=p.book.model_copy(update={"issued": e.at - timedelta(days=31)})),
    ):
        assert res.resolve(panel, e, pytest.fail, True, [], 2, {"steps": []}, rec.ERRORS) == (
            "undecided",
            "expired or overlapping calibration",
        )


def run(trust, i=2, reads=2, strict=False, base=BASE, archive=ARCHIVE):
    return scan(
        SITE,
        trust,
        RAW,
        f"Y-A-Y-{i}-1",
        reads,
        strict,
        base=base,
        archive=archive,
        strategy="reserve",
    )[0]["check"]


@pytest.mark.parametrize(
    "i,expected",
    list(
        enumerate(
            [
                "review",
                "review",
                "supported",
                "review",
                "undecided",
                "supported",
                "undecided",
                "undecided",
                "undecided",
            ]
        )
    ),
)
def test_cli_and_investigation(inputs, i, expected):
    _, _, trust, _ = inputs
    check = run(trust, i)
    actual = investigate(
        RAW, False, True, target=(SITE, f"Y-A-Y-{i}-1"), reads=2, strategy="reserve"
    )["recovery"][0]["check"]
    assert check == actual and check["decision"] == expected
    if i == 6:
        assert check["original"] and "resolution" not in check
    if i == 8:
        assert check["reason"] == "reserve control maps disagree"
    if expected != "undecided":
        assert check["resolution"]["head"] == check["audit_head"]
        assert check["reads"] == 2 and check["resolution"]["score"] == 90


def test_missing_assets_budget_and_archive(inputs, tmp_path):
    _, _, trust, _ = inputs
    for kwargs in ({"reads": 1}, {"strict": True}):
        result = run(trust, **kwargs)
        assert result["decision"] == "undecided" and not result["reads"]
    assert run(trust, archive=tmp_path / "missing.jsonl")["decision"] == "undecided"
    for path in (*BASE.glob("*Index.json"), BASE / "reviewers.json", BASE / "reserve.json"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    check = run(trust, base=tmp_path)
    assert check["reason"] == "reserve calibration unverified" and check["reads"] == 0
    (tmp_path / "reserve-pin.json").write_bytes((BASE / "reserve-pin.json").read_bytes())
    check = run(trust, base=tmp_path)
    assert check["reason"] == "reserve report unavailable or invalid" and check["reads"] == 1


def test_no_current_label_in_mail_policy(inputs):
    pytest.importorskip("sklearn")
    from lab.resolution_public import evaluate

    p, *_ = inputs
    predictions = [((True, 90),) * 5] * 4
    yes, no = [
        evaluate([("content", truth)] * 4, predictions, {"local": p.profile}, False)["results"]
        for truth in (True, False)
    ]
    for k in yes:
        assert yes[k]["reads"] == no[k]["reads"]
        assert yes[k]["correct"] == no[k]["false_review"]
        assert no[k]["correct"] == yes[k]["wrong_support"]


def test_frozen_results():
    signed = json.loads((ROOT / "docs/resolution-signed.json").read_text())["scenarios"]
    s = signed["two"]
    assert s["prior"]["undecided"] == 256
    assert s["guard_reserve"]["recovered_correct"] == 120
    assert s["guard_both_reversed"]["recovered_wrong"] == 16
    data = json.loads((ROOT / "docs/resolution-public.json").read_text())["targets"]
    assert data["YouTube"]["original"]["results"]["local"]["undecided"] == 653
    for trial in data.values():
        for r in trial["original"]["results"].values():
            assert (
                sum(r[k] for k in ("correct", "wrong_support", "false_review", "undecided"))
                == trial["n"]
            )
        assert trial["original"]["results"]["local"] == trial["reversal"]["results"]["local"]


@pytest.mark.parametrize(
    "idx,budget,decision,reserve_reads",
    [
        (0, 3, "review", 0),
        (2, 3, "supported", 0),
        (2, 2, "undecided", 2),
        (3, 3, "review", 2),
        (3, 1, "undecided", 0),
    ],
)
def test_review_recheck(inputs, idx, budget, decision, reserve_reads):
    _, _, trust, _ = inputs

    def check(strategy):
        return scan(
            SITE,
            trust,
            RAW,
            f"Y-A-Y-{idx}-1",
            budget,
            base=BASE,
            archive=ARCHIVE,
            strategy=strategy,
        )[0]["check"]

    original = check("balanced")
    new = check("recheck")
    assert original["audit_head"] == new["audit_head"]
    assert new["decision"] == decision
    assert new["steps"][: original["reads"]] == original["steps"]
    assert new["reads"] == original["reads"] + reserve_reads <= budget
    assert new["decision"] == original["decision"] or (
        decision == "review" and original["decision"] == "undecided"
    )
    if reserve_reads:
        assert new["resolution"]["head"] != new["audit_head"]


def test_recheck_held_out_invariants():
    data = json.loads((ROOT / "docs/resolution-public.json").read_text())["targets"]
    for target in data.values():
        for regime in ("original", "reversal"):
            rows = target[regime]["results"]
            base = rows["sparse"]
            for j in range(3):
                new = rows[f"recheck_{j}"]
                assert new["reads"] <= 3 * target["n"]
                assert new["wrong_support"] == base["wrong_support"]
                assert new["correct"] >= base["correct"]
                assert new["undecided"] <= base["undecided"]


def test_field_paths_and_export(monkeypatch, tmp_path, capsys):
    import sys
    from shutil import copyfile, copytree

    from hellix import recover, trust

    for module in (trust, rec, log):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    folder = rec.folder(SITE)
    state = tmp_path / ".hellix"
    copytree(BASE, folder, ignore=lambda *args: ["reviewers.json", "reserve-pin.json"])
    copyfile(ROOT / "bench/recovery-collectors.json", state / "collectors.json")
    log.location(SITE).parent.mkdir()
    copyfile(ARCHIVE, log.location(SITE))
    for group, pin in (("reviewers", "reviewers.json"), ("reserve", "reserve-pin.json")):
        (state / group).mkdir()
        copyfile(BASE / pin, state / group / (folder.name + ".json"))
    trace = tmp_path / "capture.jsonl"
    trace.write_bytes(RAW)
    dest = tmp_path / "result.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "recover",
            SITE,
            "--action",
            "Y-A-Y-3-1",
            "--trace",
            str(trace),
            "--strategy",
            "recheck",
            "--reads",
            "3",
            "--export",
            str(dest),
        ],
    )
    recover.main()
    result = json.loads(capsys.readouterr().out)["check"]
    assert result == json.loads(dest.read_text())["assessment"]["check"]
    assert result["assessment"]["decision"] == "undecided" and result["decision"] == "review"
    assert result["reads"] == 3

    broken = state / "reserve" / (folder.name + ".json")
    broken.write_text("{}")
    result = scan(SITE, trust.registry(), RAW, "Y-A-Y-3-1", 3, strategy="recheck")[0]["check"]
    assert (
        result["decision"] == "undecided" and result["reason"] == "reserve calibration unverified"
    )
