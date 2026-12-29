"""Create fictional records for offline replay. Private keys only exist during generation."""

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from hellix.collector import attest
from hellix.schema import Event

ROOT = Path(__file__).resolve().parents[1] / "bench"


def generate():
    public = {}
    keys = {}
    records = []

    def case(code, service, operation, events):
        for index, (kind, detail) in enumerate(events, 1):
            row = Event(
                id=f"R-{code}-{index}",
                transaction=f"SIM-{code}",
                at=datetime(2026, 12, 1, 9, tzinfo=UTC) + timedelta(seconds=index),
                service=service,
                kind=kind,
                detail=detail,
                trace="trace-" + code,
                principal="demo-user",
                resource="record-" + code,
                operation=operation,
                change_id="change-" + code,
            )
            issuer = "sim." + service + "." + row.source.lower()
            if issuer not in keys:
                key = keys[issuer] = Ed25519PrivateKey.generate()
                public[issuer] = {
                    "service": service,
                    "domain": issuer,
                    "source": row.source,
                    "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
                }
            records.append(
                attest(row, issuer, keys[issuer].sign).model_dump_json(exclude_none=True)
            )

    for amount in (1000, 10000):
        for route in ("A", "B", "C", "D"):
            events = [("request", "POST /transfers")]
            if route == "A":
                events.extend(
                    [
                        ("allow", f"Authorized INR {amount} transfer to River Studio"),
                        ("action", "Bank accepted the transfer"),
                        ("response", "HTTP 200"),
                        (
                            "clear",
                            f"Analyst reconciled the approved INR {amount} debit with the ledger",
                        ),
                    ]
                )
            else:
                events.extend(
                    [
                        ("alert", "Recipient differs from the approved payee"),
                        ("deny", f"Policy denied INR {amount} transfer to Valley Trading"),
                    ]
                )
                if route in ("B", "D"):
                    events.append(("block", "Gateway recorded a rejected transfer"))
                if route == "B":
                    events.append(("response", "HTTP 403"))
                else:
                    events.extend(
                        [
                            ("action", "Bank accepted the transfer"),
                            ("response", "HTTP 200"),
                            ("effect", f"Ledger committed an INR {amount} debit to Valley Trading"),
                        ]
                    )
            case("B" + route + str(amount), "nova.bank", "transfer", events)

    for code, events in {
        "SA": [
            ("request", "GET /catalog"),
            ("response", "HTTP 200"),
            ("clear", "Analyst verified a routine catalogue view"),
        ],
        "SB": [
            ("request", "POST /cart/checkout"),
            ("alert", "Checkout sequence outside the expected order"),
            ("response", "HTTP 200"),
        ],
        "SC": [
            ("request", "POST /cart/checkout"),
            ("alert", "Checkout sequence outside the expected order"),
            ("block", "Gateway stopped the out-of-order purchase"),
            ("response", "HTTP 403"),
        ],
        "SD": [("request", "POST /cart/checkout"), ("response", "HTTP 200")],
    }.items():
        case(code, "orbit.shop", "checkout" if code != "SA" else "browse", events)

    for code, name in [
        ("FA", "notes.txt"),
        ("FB", "training.txt"),
        ("FC", "training.txt"),
        ("FD", "training.txt"),
    ]:
        case(
            code,
            "parcel.files",
            "download",
            [("request", f"GET /samples/{name}"), ("response", "HTTP 200")],
        )
    case(
        "FX",
        "relay.lab",
        "observe",
        [("flow", "Synthetic traffic population for a separate active learning exercise")],
    )
    return records, public


if __name__ == "__main__":
    records, public = generate()
    for name, content in [
        ("range.jsonl", "\n".join(records)),
        ("range-collectors.json", json.dumps(public, indent=2)),
    ]:
        with (ROOT / name).open("x", encoding="utf8", newline="\n") as handle:
            handle.write(content + "\n")
