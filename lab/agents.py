"""Exhaustive source removal and planner ordering checks on synthetic cases."""

import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from hellix.engine import decide
from hellix.harness.run import investigate_case
from hellix.ingest import parse
from hellix.trust import registry


def evaluate():
    data = parse(
        (Path(__file__).resolve().parents[1] / "bench/demo.jsonl").read_text(encoding="utf8")
    )
    pins = registry(True)
    result = Counter()
    for tx in sorted({r.transaction for r in data}):
        original = [e for e in data if e.transaction == tx]
        sources = sorted({e.source for e in original})
        for size in range(1, len(sources) + 1):
            for keep in combinations(sources, size):
                events = [r for r in original if r.source in keep]
                result["views"] += 1
                direct = decide(events, pins)
                for provider in (False, lambda opts, _: opts[-1], lambda *_: "invalid"):
                    report = investigate_case(events, pins, provider=provider)
                    result["completed"] += 1
                    result["source_reads"] += len(report["trace"])
                    result["mismatches"] += int(report["outcome"] != direct["verdict"])
                    result["bad_citations"] += int(
                        not set(report["citations"]) <= {e.id for e in events}
                    )
                    result["false_confirmations"] += int(
                        report["outcome"] == "Impact confirmed"
                        and (
                            tx != "HX-1042"
                            or not {"Application", "Audit", "Authorization"} <= set(keep)
                        )
                    )
                if size > 1:
                    exhausted = investigate_case(events, pins, budget=size - 1, provider=False)
                    result["partial_runs"] += 1
                    result["premature"] += int("outcome" in exhausted)
    return dict(result)


if __name__ == "__main__":
    summary = evaluate()
    print(json.dumps(summary, indent=2))
    raise SystemExit(
        int(
            any(
                summary[k]
                for k in ("mismatches", "bad_citations", "false_confirmations", "premature")
            )
        )
    )
