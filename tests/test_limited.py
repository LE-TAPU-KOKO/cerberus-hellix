import json
from dataclasses import replace
from datetime import timedelta
from math import comb

import pytest
from cryptography.exceptions import InvalidSignature

from hellix import batch, limited
from hellix import recovery as rec
from hellix import resolution as res
from hellix import transparency as log
from hellix.api import investigate, recovery_demo
from hellix.ingest import parse
from hellix.recover import scan
from hellix.trust import ROOT, Registry

BASE = ROOT / "bench/recovery"
RAW = recovery_demo().encode()
SITE = "harbor.demo"
ID = "Y-A-Y-3-1"


@pytest.fixture
def setup():
    book = rec.load(BASE / "batch.json", batch.Batch, 4000000)
    pin = rec.load(BASE / "batch-pin.json", batch.Pin, 16000)
    prior = rec.load(BASE / "reviewers.json", res.Anchor, 16000)
    trust = Registry(json.loads((ROOT / "bench/recovery-collectors.json").read_text()))
    return book, pin, prior, trust


def test_upper_finite_exact_coverage():
    for total, n in ((22, 8), (64, 16), (131, 32), (512, 48)):
        for bad in range(total + 1):
            uncovered = sum(
                comb(bad, k) * comb(total - bad, n - k)
                for k in range(max(0, n + bad - total), min(n, bad) + 1)
                if bad - k > limited.upper_count(total, n, max(0, k - 1))
            )
            assert uncovered * 20 <= comb(total, n)
    assert limited.upper_count(4096, 0, 0) == 4096
    assert limited.upper_count(64, 64, 64) == 0
    assert limited.upper_count(121, 48, 0) == 8


@pytest.mark.parametrize(
    "N,n,k", [(4096, 32, 0), (250, 48, 2), (200, 16, 12), (64, 16, 0), (48, 24, 22)]
)
def test_exact_against_reference(N, n, k):
    hg = pytest.importorskip("scipy.stats").hypergeom
    x = limited.upper_count(N, n, k)
    assert hg.cdf(k + 1, N, x + k + 1, n) > 0.05
    if x < N - n:
        assert hg.cdf(k + 1, N, x + k + 2, n) <= 0.05


@pytest.mark.parametrize("counts", [(9, 10, 5), (0, 4, 0), (8, 8, 8), (1, 1, 0)])
def test_fisher_by_class(counts):
    fisher = pytest.importorskip("scipy.stats").fisher_exact
    a, b, both = counts
    pairs = (
        [(81, 72)] * both
        + [(81, -72)] * (a - both)
        + [(-81, 72)] * (b - both)
        + [(-81, -72)] * (16 - a - b + both)
    )
    out = limited.dependence(pairs, dict.fromkeys(range(16), False))
    assert out[0]["p"] == pytest.approx(
        fisher([[both, a - both], [b - both, 16 - a - b + both]], alternative="greater").pvalue,
        abs=1e-7,
    )
    assert out[1]["n"] == 0 and not out[1]["flag"]


def test_sampling_is_exact_and_fixed():
    f = limited.Frame.freeze([(70 + i % 27, 81 + i % 9) for i in range(512)])
    for b in limited.BUDGETS:
        d = f.draw(b, "locked")
        assert len(set(d.background + d.targeted)) == b and d == f.draw(b, "locked")
        assert set(d.targeted).issubset(d.candidates)
        labels = dict.fromkeys(d.background + d.targeted, True)
        with pytest.raises(ValueError):
            f.assess(b, "locked", {**labels, 999: True})
        if b:
            with pytest.raises(ValueError):
                f.assess(b, "other", labels)
        r = f.assess(b, "locked", labels)
        assert r["release"] == (b >= 32)
    with pytest.raises(ValueError):
        f.draw(33, "locked")
    for v in [49, 101, False, 70.0]:
        with pytest.raises(ValueError):
            limited.Frame.freeze([(v, 80)])


def test_exact_copy_and_shared_failures():
    for votes in [[(95, 95)] * 512, [(80 + i % 17, 80 + i % 17) for i in range(512)]]:
        f = limited.Frame.freeze(votes)
        result = f.assess(32, "q", dict.fromkeys(f.draw(32, "q").targeted, True))
        assert result["passes_bound"] and not result["release"] and result["flags"]
    f = limited.Frame.freeze([(81 + i % 9, 95) for i in range(512)])
    result = f.assess(32, "q", dict.fromkeys(f.draw(32, "q").targeted, False))
    assert not result["release"] and "repeated joint review errors" in result["flags"]
    assert not limited.Frame.freeze([(85, 90), (70, -80)], [False, True]).candidates


def test_batch_service_and_anchors(setup):
    book, pin, prior, t = setup
    for change in (
        {"service": "other"},
        {"head": "0" * 64},
        {"seed": "0" * 64},
        {"drawn": pin.drawn + timedelta(seconds=1)},
        {"commitment": "0" * 64},
        {"reviewers": (prior.reviewers[0], pin.reviewers[1])},
        {"reviewers": (pin.reviewers[0], book.cohort.window.witnesses[1])},
    ):
        with pytest.raises(ValueError):
            batch.validate(book, pin.model_copy(update=change), prior, t)
    with pytest.raises(InvalidSignature):
        batch.validate(book.model_copy(update={"seals": book.seals[::-1]}), pin, prior, t)
    for change in (
        {"labels": book.labels[1:]},
        {"cohort": book.cohort.model_copy(update={"entries": book.cohort.entries[::-1]})},
    ):
        with pytest.raises(ValueError):
            batch.validate(book.model_copy(update=change), pin, prior, t)


def test_exact_report_and_action_binding(setup):
    panel = batch.validate(*setup)
    e = next(r for r in parse(RAW.decode()) if r.id == ID)

    def fetch(name):
        return rec.load(BASE / (log.scope(e) + "-batch-" + name + ".json"), res.Report, 400000)

    def resolve(p=panel, event=e, get=fetch):
        return batch.resolve(p, event, get, 2, {"steps": []}, rec.ERRORS)

    assert resolve()[0] == "review"
    assert resolve(event=e.model_copy(update={"transaction": "foreign"}))[0] == "undecided"
    assert resolve(p=replace(panel, held={3}), get=pytest.fail)[1] == "audit sample excluded"
    assert (
        resolve(p=replace(panel, result={**panel.result, "flags": ["linked"]}), get=pytest.fail)[1]
        == "possible shared failure"
    )
    assert (
        resolve(p=replace(panel, result={**panel.result, "release": False}), get=pytest.fail)[1]
        == "insufficient finite audit"
    )
    for update in (
        {"score": 72},
        {"head": "0" * 64},
        {"service": "foreign"},
        {"observed": e.at - timedelta(seconds=1)},
    ):
        assert (
            resolve(get=lambda name, update=update: fetch(name).model_copy(update=update))[0]
            == "undecided"
        )


def test_cli_and_api_match(setup, tmp_path):
    _, _, _, trust = setup

    def field(budget=2, strict=False, base=BASE):
        return scan(
            SITE,
            trust,
            RAW,
            ID,
            budget,
            strict,
            base=base,
            archive=ROOT / "bench/recovery-log.jsonl",
            strategy="batch",
        )[0]["check"]

    ui = investigate(RAW, False, True, target=(SITE, ID), reads=2, strategy="batch")["recovery"][0][
        "check"
    ]
    assert ui == field() and ui["reads"] == 2 and ui["decision"] == "review"
    assert ui["batch"]["upper_count"] == 8 and ui["batch"]["remaining"] == 73
    for f in (*BASE.glob("*Index.json"), BASE / "reviewers.json", BASE / "batch.json"):
        (tmp_path / f.name).write_bytes(f.read_bytes())
    for result in (field(0), field(1), field(strict=True), field(base=tmp_path)):
        assert result["decision"] == "undecided" and result["reads"] == 0
    (tmp_path / "batch-pin.json").write_bytes((BASE / "batch-pin.json").read_bytes())
    assert field(base=tmp_path)["reason"] == "batch report unavailable or invalid"


def test_flow_steps_and_rebinding(monkeypatch, tmp_path, capsys):
    import sys

    pytest.importorskip("scipy")
    from hellix import flow_audit as f

    data = f.Population(
        pilot=16,
        rows=tuple(
            f.Flow(id=f"row-{i}", ms=i + 1, sent=i * 7, received=i * 5, packets=i + 1)
            for i in range(512)
        ),
    )
    s = "1" * 64
    t = "2" * 64
    pilot = f.run(data, s)
    training = f.Answers(
        assignment=pilot["assignment"],
        labels={k: int(k.split("-")[1]) > 90 for k in pilot["requested"]},
    )
    locked = f.run(data, s, training)
    audit = f.run(data, s, training, t)
    assert locked["cohort"] == audit["cohort"]
    assert len(audit["requested"]) == 32 and not set(audit["requested"]) & set(pilot["requested"])
    outcome = f.Answers(
        assignment=audit["assignment"], labels=dict.fromkeys(audit["requested"], True)
    )
    result = f.run(data, s, training, t, outcome)
    assert not set(result["review"]) & (training.labels.keys() | outcome.labels.keys())
    assert result["labels_used"] + len(result["review"]) + result["deferred"] == 512
    with pytest.raises(ValueError):
        f.run(data, s, training, s)
    with pytest.raises(ValueError):
        f.run(data, s, training, "3" * 64, outcome)
    with pytest.raises(ValueError):
        f.run(data.model_copy(update={"rows": data.rows[::-1]}), s, training, t, outcome)
    files = [tmp_path / name for name in ("population.json", "pilot.json", "audit.json")]
    for path, obj in zip(files, (data, training, outcome), strict=True):
        path.write_text(obj.model_dump_json())
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "flow_audit",
            str(files[0]),
            "--pilot-seed",
            s,
            "--training",
            str(files[1]),
            "--audit-seed",
            t,
            "--audit",
            str(files[2]),
        ],
    )
    f.main()
    assert json.loads(capsys.readouterr().out) == result


def test_study_reporting():
    d = json.loads((ROOT / "docs/limited-followup.json").read_text())["targets"]
    assert len(d) == 5
    for site in d.values():
        for b, variants in site["pilots"].items():
            assert variants["copy"]["issued"] == 0
            for r in variants.values():
                assert int(b) + r["audits"] + r["deferred"] + r["review"] == pytest.approx(
                    site["size"]
                )
                assert r["wrong"] <= r["review"] <= r["raw_reviews"] and r["issued"] <= r["initial"]
    transfer = json.loads((ROOT / "docs/limited-public.json").read_text())["targets"]
    assert len(transfer) == 3
    assert all(x["natural"]["budgets"]["32"]["review"] == 0 for x in transfer.values())


def test_identical_directions_distinct_scores():
    pairs = [(80 + i % 15, 98 - i % 10) if i % 2 else (-81, -88) for i in range(1024)]
    f = limited.Frame.freeze(pairs)
    draw = f.draw(32, "check")
    report = f.assess(32, "check", dict.fromkeys(draw.targeted, True))
    assert report["pre_direction"] and not report["release"]
    assert report["flags"] == ["identical directions across mixed cases"]
    assert not limited.resemblance([(82, 83)] * 1024)["direction_flag"]


def test_issued_snapshots():
    data = json.loads((ROOT / "docs/limited-signed.json").read_text())["targets"]
    for name, item in data.items():
        for n in (32, 64):
            s = item[f"snapshot_{n}"]
            assert s["audit"]["budget"] == n
            assert s["reviews"] * 2 == s["reads"]
            assert s["wrong"] <= s["reviews"]
            if name in ("constant", "copy", "disguised"):
                assert s["reviews"] == 0
                assert s["audit"]["flags"]
