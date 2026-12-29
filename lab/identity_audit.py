"""Aggregate-only annotation coverage audit. Diagnostic joins cannot change study labels."""

import gzip
import hashlib
import json

from lab.behavior import blocks
from lab.identity_data import BASE, ROOT


def audit():
    source = json.loads((ROOT / "docs/identity-sources.json").read_text())
    data = next((BASE / "truth").glob("*.bin")).read_bytes()
    if hashlib.sha256(data).hexdigest() != source["truth"]["sha256"]:
        raise ValueError("Annotation mismatch")
    target = {
        tuple(x.split(b","))
        for x in gzip.decompress(data).splitlines()
        if 691200 <= int(x.partition(b",")[0]) < 777600
    }
    times = {t for t, *_ in target}
    exact = set()
    recipients = set()
    devices = set()
    users = set()
    for line in blocks("lanl"):
        if line.partition(b",")[0] not in times:
            continue
        t, actor, recipient, src, dst, _ = line.split(b",", 5)
        exact.add((t, actor, src, dst))
        recipients.add((t, recipient, src, dst))
        devices.add((t, src, dst))
        users.add((t, actor))
    missing = target - exact
    return {
        "annotations": len(target),
        "matched": len(target & exact),
        "missing": len(missing),
        "missing_with_recipient_match": len(missing & recipients),
        "missing_with_device_pair_and_time": sum((t, s, d) in devices for t, u, s, d in missing),
        "missing_with_user_and_time": sum((t, u) in users for t, u, s, d in missing),
    }


if __name__ == "__main__":
    report = audit()
    print(report)
    (ROOT / "docs/identity-coverage.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
