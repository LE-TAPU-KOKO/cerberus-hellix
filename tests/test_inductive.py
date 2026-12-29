import json
from pathlib import Path

import numpy as np
import pytest

from hellix import inductive as g
from hellix.api import identity_demo, investigate


def dummy():
    rng = np.random.default_rng(33)

    def normal(*shape):
        return rng.standard_normal(shape).astype(np.float32) * 0.2

    return {
        "message.weight": normal(7, g.WIDTH),
        "message.bias": normal(7),
        "attention.weight": normal(1, 7),
        "decay": np.array(0.0),
        "update.weight": normal(7, 14),
        "update.bias": normal(7),
        "out.weight": normal(5, 7),
        "out.bias": normal(5),
    }


def events(n):
    return [(i // 2, i % 31, (i // 3) % 8, i % 2) for i in range(n)]


def test_cold_tie_and_population_boundaries():
    rows = [
        (0, "a", "p", 0),
        (0, "b", "p", 0),
        (1, "c", "p", 1),
        (2, "a", "q", 0),
        (3, "c", "p", 0),
    ]
    x, y, t, _ = g.encode(rows)
    s, f, k, _, _ = g.run(x, y, t, dummy(), [0.0, 0.0])
    assert k.tolist() == [2, 2, 1, 0, 0] and f.tolist() == [False, False, True, True, True]
    assert (s[:2] == 0).all() and (s[2:] > 0).all()
    assert not x[:2].any() and not x[2, 0].any() and y[4].tolist() == [0, 0]
    assert x[2, 1, :, 0].sum() == 2
    with pytest.raises(ValueError):
        g.encode(rows[::-1])


def test_id_and_label_invariance_and_deduplication():
    rows = events(60)
    x, y, t, labels = g.encode(rows)
    other = [(a, b + 600, c + 200, 1 - d) for a, b, c, d in rows]
    renamed = g.encode(other)
    for i, p in enumerate([x, y, t]):
        assert np.array_equal(renamed[i], p)
    assert np.array_equal(renamed[-1], 1 - labels)
    reordered = [e for i in range(0, len(rows), 2) for e in rows[i : i + 2][::-1]]
    assert np.array_equal(g.encode(reordered)[0][np.arange(len(rows)) ^ 1], x)
    assert g.encode([(1, "a", "o", 0), (1, "a", "o", 1)])[-1].tolist() == [1]


def test_delayed_learning_and_retention():
    w = dummy()
    x, y, t, _ = g.encode(events(1700))
    opts = {"thresholds": [1.0, 1.0], "local": True, "adapt": True}
    full = g.run(x, y, t, w, **opts)
    prefix = g.run(x[:702], y[:702], t[:702], w, **opts)
    assert full[4] == 4
    assert np.allclose(full[0][:702], prefix[0])
    assert np.array_equal(full[1][:702], prefix[1])
    frozen = g.run(x, y, t, w, [1.0, 1.0])
    assert np.allclose(full[0][:512], frozen[0][:512])
    assert not np.allclose(full[0][512:], frozen[0][512:])
    assert np.linalg.norm(full[3] - g.head(w)) <= 1.500001
    guard = g.RetentionGuard(w, x[:120], y[:120])
    forced = guard.project(g.head(w) * 100, g.head(w))
    assert guard.constrained == 1 and guard.evaluate(forced) <= guard.limit
    assert [s.stop for s in g.blocks(np.array([0] * 514 + [1] * 4))] == [514, 518]


def test_no_fabricated_identity_from_group():
    rows = [(1, "a", "p", "web"), (2, "b", "q", "web"), (3, "c", "r", None), (4, "d", "s", None)]
    result = list(g.backoff(rows, dummy(), [1, 1], True))
    assert result[1][0][2] == 2 and result[1][1][2] == 1 and result[1][2]
    assert not result[-1][2] and result[-1][1][2] == 2


def test_shadow_isolation(monkeypatch):
    raw = "\n".join(
        line
        for line in identity_demo().splitlines()
        if json.loads(line)["principal"] != "sam" or json.loads(line)["id"] == "I-118"
    ).encode()
    monkeypatch.setattr(g, "load", lambda: (dummy(), [1.0, 1.0]))
    report = investigate(raw, False, True)
    item = next(c for c in report["cases"] if c["id"] == "SESSION-118")
    assert item["graph"]["inductive"]["I-118"]["context"] == "known origin"
    assert not investigate(raw, False)["behavior"]["steps"]

    def broken():
        raise OSError()

    monkeypatch.setattr(g, "load", broken)
    failed = investigate(raw, False, True)
    assert failed["behavior"]["inductive"]["state"] == "error"
    for a, b in zip(report["cases"], failed["cases"], strict=True):
        assert a["verdict"] == b["verdict"] and a["support"] == b["support"]


def test_independent_reports():
    docs = Path(__file__).resolve().parents[1] / "docs"
    report = json.loads((docs / "inductive-results.json").read_text())
    assert not report["eligible"]
    assert report["development"]["max_error"] < 1e-4
    for site, v in report["external"].items():
        for m in v["models"].values():
            assert m["unknown"]["scored"] == m["unknown"]["flags"] == 0
            assert m["first"]["n"] == m["peer"]["n"] + m["unknown"]["n"]
            assert m["all"]["n"] == m["first"]["n"] + m["returning"]["n"]
            if site == "ssh":
                assert m["all"]["recall"] is None and m["all"]["background_per_100k"] is None
        assert v["models"]["calibrated"]["all"]["nll"] == v["models"]["graph"]["all"]["nll"]
    guard = json.loads((docs / "inductive-guard.json").read_text())
    assert all(r["peak"] <= r["limit"] for r in guard.values())


def test_torch_parity():
    torch = pytest.importorskip("torch")
    from lab.inductive_train import TemporalNet

    model = TemporalNet()
    x, _, _, _ = g.encode(events(90))
    w = {key: v.numpy() for key, v in model.state_dict().items()}
    logits = g.represent(x, w) @ w["out.weight"].T + w["out.bias"]
    np.testing.assert_allclose(model(torch.from_numpy(x)).detach().numpy(), logits, atol=1e-5)


def test_retrospective_ceiling_respects_ties_and_abstention():
    pytest.importorskip("sklearn")
    from lab.cold_budget import ceiling

    # A second mark ties with two background events. Only one background flag is allowed.
    scores = np.array([9, 8, 7, 7, 7] + [1] * 98)
    groups = np.array([2] + [1] * 102)
    truth = np.array([1, 1, 1] + [0] * 100)
    row = ceiling(scores, groups, truth)
    assert row["budget"] == row["reachable"] == 1
    assert row["scorable_marks"] == 2 and row["marked"] == 3
    assert ceiling(scores, groups * 0 + 2, truth)["reachable"] == 0
    assert ceiling(scores, groups, truth * 0)["recall_ceiling"] is None


def test_service_isolation_and_snapshot_reset(monkeypatch):
    monkeypatch.setattr(g, "load", lambda: (dummy(), [1.0, 1.0]))
    entries = [
        {
            "service": name,
            "id": str(i),
            "transaction": "tx",
            "principal": str(i),
            "origin": "desk",
            "at": f"2025-01-01T00:00:0{i}Z",
        }
        for i, name in enumerate(["a", "b", "a"])
    ]
    tx = {"tx": {"graph": {"inductive": {}}}}
    report = g.annotate([(None, entries)], tx)
    assert report["scored"] == 1 and report["abstained"] == 2
    assert tx["tx"]["graph"]["inductive"]["2"]["context"] == "known origin"
    assert g.annotate([(None, entries[2:])], tx)["abstained"] == 1
