"""Deterministic policy smoke suite. Truth is separate from observed records."""

import hashlib
import json
from pathlib import Path

from hellix.engine import POLICY, analyze
from hellix.ingest import parse
from hellix.trust import registry

BASE = Path(__file__).resolve().parents[1] / "bench"


def evaluate():
    raw = (BASE / "demo.jsonl").read_bytes()
    data = parse(raw.decode())
    truth = json.loads((BASE / "expected.json").read_text())
    sources = sorted({e.source for e in data})
    runs = []
    for name, hidden in [
        ("All sources", []),
        *((f"Without {s}", [s]) for s in sources),
        ("Network only", [s for s in sources if s != "Network"]),
    ]:
        report = analyze(data, hidden, trust=registry(True))
        outcomes = {c["id"]: c["verdict"] for c in report["cases"]}
        support = {e.id: e for e in data if e.source not in hidden}
        if outcomes.keys() - truth.keys():
            raise ValueError("Missing expectation for observed case")
        runs.append(
            {
                "name": name,
                "visible": len(outcomes),
                "changed": sum(truth[k] != v for k, v in outcomes.items()),
                "absent": len(truth) - len(outcomes),
                "unsupported": sum(
                    v == "Impact confirmed"
                    and (
                        truth.get(k) != v
                        or "Authorization" in hidden
                        or "Application" in hidden
                        or "Audit" in hidden
                    )
                    for k, v in outcomes.items()
                ),
                "missing_citations": sum(
                    not c["support"]
                    or any(
                        i not in support or support[i].transaction != c["id"] for i in c["support"]
                    )
                    for c in report["cases"]
                ),
            }
        )
    return {"policy": POLICY, "sha256": hashlib.sha256(raw).hexdigest(), "runs": runs}


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps(result, indent=2))
    raise SystemExit(
        int(
            result["runs"][0]["changed"] > 0
            or result["runs"][0]["absent"] > 0
            or any(r["unsupported"] or r["missing_citations"] for r in result["runs"])
        )
    )
