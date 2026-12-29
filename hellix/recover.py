"""Read-only audit of a locally configured service, including an empty delivery."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from . import recovery, transparency
from .ingest import parse
from .lineage import evaluate_rows
from .trust import registry


def scan(
    service,
    trust,
    raw=b"",
    action=None,
    reads=0,
    unanimous=False,
    *,
    base=None,
    archive=None,
    strategy="legacy",
):
    if reads and not action:
        raise ValueError("Select an authorization to request evidence")
    if not any(p.service == service and p.source in recovery.ROLES for p, _ in trust.pins.values()):
        raise ValueError("Service lacks pinned inventories")
    records = parse(raw.decode("utf8")) if raw.strip() else []
    if any(e.service != service for e in records):
        raise ValueError("Expected a single configured service")
    lookup = {e.id: e for e in records}
    window, index = transparency.audit(
        records, trust, service, archive or transparency.location(service)
    )
    rows = []
    for e, row, receipt in evaluate_rows(records, trust):
        if "lineage" in row and trust.verify(e) == "verified":
            prior = transparency.assess(
                e,
                row,
                lookup.get(row.get("login")),
                trust,
                index.get(e.id),
                window.get("complete_window", False),
            )
            rows.append(
                {**row, "id": e.id, "receipt": receipt, "transparency": {**prior, "log": window}}
            )
    artifacts = {}
    (result,) = recovery.investigate(
        records,
        [{"intent": rows}],
        trust,
        {service: (window, index)},
        base,
        (service, action),
        reads,
        unanimous,
        artifacts,
        strategy,
    )
    if action and "check" not in result:
        raise ValueError("Unknown authorization")
    return {**result, "window": window, "trace_digest": sha256(raw).hexdigest()}, artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service")
    parser.add_argument("--trace", type=Path)
    parser.add_argument("--action")
    parser.add_argument("--reads", type=int, choices=range(4), default=0)
    parser.add_argument(
        "--strategy",
        choices=[
            "legacy",
            "balanced",
            "expensive",
            "urgent",
            "joint",
            "reserve",
            "recheck",
            "batch",
        ],
        default="legacy",
    )
    parser.add_argument("--unanimous", action="store_true")
    parser.add_argument(
        "--export", type=Path, help="New local JSON bundle including verified artifacts"
    )
    args = parser.parse_args()
    try:
        result, artifacts = scan(
            args.service,
            registry(),
            args.trace.read_bytes() if args.trace else b"",
            args.action,
            args.reads,
            args.unanimous,
            strategy=args.strategy,
        )
        if args.export:
            with args.export.open("x", encoding="utf8") as f:
                json.dump({"assessment": result, "artifacts": artifacts}, f, indent=2)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
