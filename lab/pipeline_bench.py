"""Check complete focused runs against the existing verifier across all demo transactions."""

import json
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hellix import api, workspace
from hellix.harness.pipeline import Job, run
from hellix.trust import ROOT

SAMPLES = (
    "demo",
    "identity",
    "context",
    "select",
    "contact",
    "intent",
    "business",
    "legitimacy",
    "coordination",
    "lineage",
    "transparency",
    "recovery",
)


def evaluate():
    rows = {}
    elapsed = []
    coverage = set()
    expected = json.loads((ROOT / "bench/expected.json").read_text())
    for key in SAMPLES:
        raw = getattr(api, "demo" if key == "demo" else key + "_demo")()
        previous = api.investigate(raw.encode(), False, True)
        counts = Counter()
        withheld = 0
        for case in previous["cases"]:
            job = Job(raw=raw, sample=True, focus=case["id"])
            result = run(job)
            assert result["state"] == "complete"
            assert result["outcome"] == case["verdict"]
            if key == "demo":
                assert result["outcome"] == expected[case["id"]]
            assert result["agent"]["citations"] == case["support"]
            assert set(case["support"]) <= {e["id"] for e in case["events"]}
            assert not result["planner"]["calls"]
            assert len(result["queue"]) == len(previous["cases"])
            elapsed.append(result["elapsed_ms"])
            counts[result["outcome"]] += 1
            coverage.update(c["version"] for c in result["coverage"] if c["count"])
            if len(result["agent"]["trace"]) > 1:
                short = run(job.model_copy(update={"budget": 1}))
                assert short["state"] == "budget exhausted" and "outcome" not in short
                withheld += 1
        rows[key] = {
            "transactions": len(previous["cases"]),
            "outcomes": dict(counts),
            "one_read_withheld": withheld,
        }
        print(key, rows[key], flush=True)
    recovery = {}
    for s in ("legacy", "balanced", "expensive", "urgent", "joint", "reserve", "recheck", "batch"):
        r = run(
            Job(
                raw=api.recovery_demo(),
                sample=True,
                focus="STEP-Y-3-1",
                lookup={"service": "harbor.demo", "action": "Y-A-Y-3-1", "strategy": s, "reads": 3},
            )
        )
        assert r["recovery"]["reads"] <= 3
        recovery[s] = r["recovery"]
        coverage.update(c["version"] for c in r["coverage"] if c["count"])
    from hellix.rare_session import Session
    from hellix.rare_session import run as flow

    transcript = {
        "population": {
            "pilot": 8,
            "rows": [
                {"id": f"F{i}", "sent": i + 1, "received": i * 2, "ms": i, "packets": 2}
                for i in range(128)
            ],
        },
        "seed": "a" * 64,
        "rounds": [],
    }
    for _ in range(2):
        out = flow(Session.model_validate(transcript))
        transcript["rounds"].append(
            {"assignment": out["assignment"], "labels": dict.fromkeys(out["requested"], False)}
        )
    combined = run(Job(raw=api.demo(), sample=True, flows=transcript))
    assert combined["flow"]["trained"] == 8 and combined["outcome"] == "Impact confirmed"
    coverage.update(c["version"] for c in combined["coverage"] if c["count"])
    assert coverage == {f"0.{i}" for i in range(1, 21)}
    print("Local whole-snapshot times in ms, median", median(elapsed), "max", max(elapsed))
    return {
        "version": combined["version"],
        "cases": len(elapsed),
        "collections": rows,
        "recovery": recovery,
        "exercised": sorted(coverage, key=lambda name: int(name.split(".")[1])),
    }


if __name__ == "__main__":
    with (
        TemporaryDirectory() as folder,
        patch.object(workspace, "DB", Path(folder) / "bench.sqlite3"),
    ):
        data = evaluate()
    (ROOT / "docs/pipeline-025-results.json").write_bytes(
        (json.dumps(data, indent=2) + "\n").encode()
    )
