import json
from pathlib import Path

import pytest

pytest.importorskip("sklearn")
import numpy as np

from lab.invariants import fragments
from lab.transfer import Domain, group, metrics, syntax, target


def test_transfer_boundaries():
    assert target("https://new.local:1234/item?id=9#x") == "/item?id=9"
    assert target("relative") is None
    assert group("/item?q=%41") == group("/Item?q=a")
    assert syntax("/a?name=5") == syntax("/something?other=45")
    assert list(fragments("/test?name=abc")) == list(fragments("/test?different=abc"))
    d = Domain(
        "external",
        [("/x", 0), ("/x", 1), ("/x", 1), ("/y", 0), ("/%41", 0), (None, 0)],
        {group("/a")},
    )
    assert d.stats["positive_identical_to_negative"] == 2 and d.stats["development_overlap"] == 1
    assert d.cal[0] == d.cal[1]
    r = metrics(d, np.array([0.7, 0.7, 0.3]), 0.5, np.ones(3, bool))
    assert r["tp"] == 2 and r["fp"] == 1 and r["fp_per_100k"] == 50000


def test_study_frozen():
    docs = Path(__file__).resolve().parents[1] / "docs"
    study = json.loads((docs / "transfer-results.json").read_text())
    assert study["eligible"] == []
    for site in study["external"].values():
        for name, metric in site["frozen"].items():
            assert study["thresholds"][name] == metric["threshold"]
            assert sum(metric[k] for k in ("tn", "fp", "tp", "fn")) == site["sample"]["rows"]
            paired = site["adaptation"][name]
            assert paired["before"]["ap"] == paired["after"]["ap"]
