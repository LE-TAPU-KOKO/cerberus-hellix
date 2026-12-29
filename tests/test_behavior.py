import numpy as np
import pytest
from fastapi import HTTPException

from hellix import graph
from hellix.api import demo, identity_demo, investigate
from hellix.behavior import PAD, VOCAB, Timeline, explain, gru, observations, token
from hellix.local_history import LocalHistory, percentile


def test_causal_fanout_and_alias_invariance():
    source = [
        (1, "a", "x", 0),
        (1, "b", "x", 1),
        (2, "a", "x", 1),
        (2, "a", "y", 0),
        (3, "a", "x", 0),
    ]
    rows = list(observations(source))
    assert len(rows) == 4 and rows[0][2][-1] == rows[1][2][-1] == 0
    step = explain(rows[2][2][-1])
    assert step["shared"] and step["novel"] and rows[2][-1] == 1
    assert not explain(rows[3][2][-1])["novel"]
    renamed = [(t, "alias" + user, "id-" + device, 0) for t, user, device, _ in source]
    assert [row[2] for row in observations(renamed)] == [row[2] for row in rows]
    assert list(observations(source[:-1])) == rows[:-1]
    assert [row[2] for row in observations([source[1], source[0], *source[2:]])] == [
        row[2] for row in rows
    ]
    with pytest.raises(ValueError):
        list(observations(source[::-1]))


def test_vocabulary_and_runtime():
    assert {
        token(dt, n, s)
        for dt in [None, 1, 61, 3601, 86401]
        for n in [True, False]
        for s in [True, False]
    } == set(range(VOCAB))
    torch = pytest.importorskip("torch")
    torch.manual_seed(83)
    embed = torch.nn.Embedding(PAD + 1, 5)
    cell = torch.nn.GRU(5, 7, batch_first=True)
    head = torch.nn.Linear(7, VOCAB)
    x = torch.randint(0, PAD + 1, (36, 8))
    with torch.no_grad():
        actual = head(cell(embed(x))[1][-1]).numpy()
        w = {k: v.numpy() for k, v in cell.state_dict().items()}
        w.update(embedding=embed.weight.numpy(), head=head.weight.numpy(), offset=head.bias.numpy())
        np.testing.assert_allclose(gru(x.numpy(), w), actual, atol=1e-5)


def test_online_past_only():
    assert percentile({1: 999}) is None
    assert percentile({1: 990, 10: 10}) == 1
    local = LocalHistory()
    tracker = Timeline()
    first = local.advance(9, {"a": {"x"}, "b": {"x"}}, tracker)
    assert all(s["sharing"] == 0 for _, _, s, _ in first)
    second = local.advance(12, {"c": {"x"}}, tracker)
    assert second[0][2]["sharing"] == 2 and local.totals[PAD] == 0
    local.advance(3601, {"d": {"x"}}, tracker)
    assert local.totals[PAD] == 3


def test_identity_graph_signed_only_and_unchanged_outcomes(monkeypatch):
    raw = identity_demo().encode()
    original = investigate(raw, False, True)
    final = next(c for c in original["cases"] if c["id"] == "SESSION-118")
    assert original["behavior"]["steps"] == 18 and len(original["activity"]) == 1
    assert final["verdict"] == "Inconclusive"
    assert {x["prior"] for x in final["graph"]["links"]} == {"I-117", "I-111"}
    assert final["graph"]["sequences"][0]["shared"]
    assert not investigate(raw, False)["behavior"]["facts"]
    assert not investigate(raw.replace(b"station-4", b"station-0"), False)["behavior"]["facts"]
    with pytest.raises(HTTPException):
        investigate(raw + b"\n" + demo().encode(), False, True)

    def broken():
        raise OSError()

    monkeypatch.setattr(graph, "load_bundle", broken)
    failed = investigate(raw, False, True)
    assert failed["behavior"]["state"] == "error"
    assert [c["verdict"] for c in failed["cases"]] == [c["verdict"] for c in original["cases"]]


def test_graph_window_isolation_and_ties():
    def case(i, service, day, sec):
        e = {
            "id": str(i),
            "transaction": str(i),
            "service": service,
            "at": f"2026-01-0{day}T12:00:0{sec}Z",
            "principal": "sam",
            "kind": "action",
        }
        return {"id": str(i), "events": [e], "verification": {"records": {str(i): "verified"}}}

    cases = [
        case(1, "a", 1, 1),
        case(2, "b", 1, 2),
        case(3, "a", 1, 1),
        case(4, "a", 1, 3),
        case(5, "b", 3, 1),
    ]
    report = graph.build(cases)
    assert report["links"] == 0 and report["ambiguous"] == 1
    assert all(not c["graph"]["links"] for c in cases)


def test_pattern_scope_and_counterfactual():
    lines = identity_demo().splitlines()

    def final(rows):
        result = investigate("\n".join(rows).encode(), False, True)
        return next(c for c in result["cases"] if c["id"] == "SESSION-118")

    full = final(lines)
    pattern = full["graph"]["patterns"][0]
    assert len({r["case"] for r in pattern["prior_denials"]}) == 5
    assert not any(r["same_principal"] for r in pattern["prior_denials"])
    limited = final(lines[-3:])
    assert limited["graph"]["patterns"] == [] and full["support"] == limited["support"]
    assert full["verdict"] == limited["verdict"] == "Inconclusive"
    with pytest.raises(HTTPException):
        final([lines[-1].replace("station-4", "changed")])


def test_bench_contract():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "docs"
    study = json.loads((root / "behavior-results.json").read_text())
    online = json.loads((root / "behavior-online.json").read_text())
    assert not study["eligible"]
    for name, site in study["external"].items():
        for method in site["primary"].values():
            for field in ("marked", "rows", "flagged", "tp", "background_flags"):
                assert method["all"][field] == method["cold"][field] + method["warm"][field]
            assert method["all"]["rows"] == site["observations"]
        for result in online[name].values():
            assert result["rows"] == site["observations"]
            assert result["marked"] == site["primary"]["gru"]["all"]["marked"]
