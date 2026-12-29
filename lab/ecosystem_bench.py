"""Offline compatibility check against pinned public data fixtures supplied as files."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hellix import workspace
from hellix.ecosystem.formats import convert_har
from hellix.harness.pipeline import Job, run
from hellix.trust import ROOT

MITM = "https://github.com/mitmproxy/mitmproxy/blob/4422de24fe8bc6e1729144975a002656f1a02134/test/mitmproxy/data/flows/"
OTEL = "https://github.com/open-telemetry/opentelemetry-proto/blob/0373fe874d44dc914aff4d7e9bc1e064d4a10a50/examples/"
PINS = {
    "successful_log.har": ("b3c61f878a0392977abb3aa3dad475da05ef261f4302bd94cc57a1a8737377ca", 4),
    "error_log.har": ("f2e82b67b92de7ae91c01e1019b2967205b174b6802b3c66b89dfed29132363a", 3),
    "incomplete_log.har": ("e1cad5aee8cfeefd098d148691d1dc01f4d875ed786f55f979af6681f655cbeb", 4),
    "trace.json": ("f8f2870852b247f734a53ca7f022d4d942bd29732df54440494948af181bd373", 1),
}


def evaluate(folder):
    results = []
    for name, (hash_value, count) in PINS.items():
        with (folder / name).open("rb") as source:
            raw = source.read(100_001)
        if len(raw) > 100_000 or sha256(raw).hexdigest() != hash_value:
            raise ValueError("Expected the published fixture bytes for " + name)
        if name.endswith(".har"):
            doc = convert_har(raw)
            assert doc["events"] == count
            jobs = [Job(raw=doc["raw"], focus=f"har-{i + 1}") for i in range(doc["requests"])]
            link = MITM
        else:
            event = {
                "id": "T1",
                "at": "2018-12-13T14:51:00Z",
                "transaction": "synthetic",
                "service": "my.service",
                "kind": "request",
                "detail": "GET /",
                "trace": "5B8EFFF798038103D269B633813FC60C",
            }
            jobs = [
                Job.model_validate(
                    {
                        "raw": json.dumps(event),
                        "artifacts": [
                            {
                                "tool": "otlp",
                                "event": "T1",
                                "content": raw.decode(),
                                "sha256": hash_value,
                            }
                        ],
                    }
                )
            ]
            link = OTEL
        outputs = [run(job) for job in jobs]
        assert all(
            out["state"] == "complete"
            and out["outcome"] != "Impact confirmed"
            and not out["planner"]["calls"]
            for out in outputs
        )
        if link == OTEL:
            row = outputs[0]["ecosystem"]["imports"][0]
            assert row["state"] == "accepted" and row["facts"]["spans"] == count
        results.append(
            {
                "source": link + name,
                "sha256": hash_value,
                "events" if link == MITM else "linked_spans": count,
                "investigations": len(outputs),
                "outcomes": [out["outcome"] for out in outputs],
            }
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    with (
        TemporaryDirectory() as sandbox,
        patch.object(workspace, "DB", Path(sandbox) / "test.sqlite3"),
    ):
        data = evaluate(parser.parse_args().folder)
    (ROOT / "docs/ecosystem-results.json").write_bytes((json.dumps(data, indent=2) + "\n").encode())
    print(
        "Verified",
        len(data),
        "upstream fixtures and",
        sum(d["investigations"] for d in data),
        "investigations.",
    )
