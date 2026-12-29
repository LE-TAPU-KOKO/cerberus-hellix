"""Opt-in, local run receipts. No event text, provider responses or flow tables."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException

from .. import workspace
from ..transparency import digest


def recent(sample, service, txn):
    if not workspace.DB.exists():
        return []
    with workspace.connect() as db:
        return [
            dict(row)
            for row in db.execute(
                """SELECT id,saved,outcome,snapshot,receipt FROM runs WHERE sample=? AND service=? AND txn=?
               ORDER BY saved DESC LIMIT 5""",
                (sample, service, txn),
            )
        ]


def save(receipt):
    body = json.dumps(receipt, allow_nan=False)
    if len(body) > 1_000_000:
        raise HTTPException(413, "Receipt too large. Export without saving.")
    key = uuid4().hex
    with workspace.connect(True) as db:
        if db.execute("SELECT count(*) FROM runs").fetchone()[0] >= 1000:
            raise HTTPException(409, "Journal full. Remove an old receipt first.")
        db.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?)",
            (
                key,
                datetime.now(UTC).isoformat(),
                receipt["profile"] == "sample",
                receipt["service"],
                receipt["case"],
                receipt["snapshot"],
                receipt["outcome"],
                receipt["digest"],
                body,
            ),
        )
    return key


def listing():
    with workspace.connect() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT id,saved,sample,service,txn,outcome FROM runs ORDER BY saved DESC"
            )
        ]


def load(key):
    with workspace.connect() as db:
        row = db.execute("SELECT receipt,body FROM runs WHERE id=?", (key,)).fetchone()
    if row is None:
        raise HTTPException(404, "Unknown receipt.")
    try:
        data = json.loads(row["body"])
        key_hash = data.pop("digest")
        if key_hash != row["receipt"] or key_hash != digest(data):
            raise ValueError("Digest mismatch")
        return {**data, "digest": key_hash}
    except (ValueError, AttributeError, TypeError, KeyError, RecursionError):
        raise HTTPException(409, "Receipt integrity check failed.") from None


def forget(key):
    with workspace.connect(True) as db:
        if not db.execute("DELETE FROM runs WHERE id=?", (key,)).rowcount:
            raise HTTPException(404, "Unknown receipt.")
    return {"removed": True}
