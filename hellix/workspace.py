"""Opt-in, single-user local storage. Memory is never a source of evidence."""

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi import Path as Parameter
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from .ingest import MAX_EVENTS, parse

DB = Path(__file__).resolve().parents[1] / ".hellix/workstation.sqlite3"
MAX_BYTES = 5 * 1024 * 1024
Stream = Annotated[str, Parameter(pattern=r"^[A-Za-z0-9_-]{1,48}$")]
SCHEMA = """
CREATE TABLE IF NOT EXISTS captures (
 id TEXT PRIMARY KEY, started REAL NOT NULL, body TEXT NOT NULL, result TEXT);
CREATE TABLE IF NOT EXISTS feed (
 seq INTEGER PRIMARY KEY AUTOINCREMENT, stream TEXT NOT NULL, eid TEXT NOT NULL,
 body TEXT NOT NULL, received TEXT NOT NULL, UNIQUE(stream,eid));
CREATE TABLE IF NOT EXISTS memory (
 id TEXT PRIMARY KEY, saved TEXT NOT NULL, sample INTEGER NOT NULL,
 service TEXT NOT NULL, txn TEXT NOT NULL, digest TEXT NOT NULL,
 outcome TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL,
 body TEXT NOT NULL, report TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs (
 id TEXT PRIMARY KEY, saved TEXT NOT NULL, sample INTEGER NOT NULL, service TEXT NOT NULL,
 txn TEXT NOT NULL, snapshot TEXT NOT NULL, outcome TEXT NOT NULL, receipt TEXT NOT NULL, body TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS run_scope ON runs(sample,service,txn,saved);
CREATE INDEX IF NOT EXISTS related ON memory(sample,service,txn,saved);
"""
FIELDS = "id,saved,sample,service,txn,digest,outcome,status,note"


@contextmanager
def connect(write=False):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db


async def read_body(request, content_type="application/x-ndjson", limit=MAX_BYTES):
    if request.headers.get("content-type", "").split(";")[0] != content_type:
        raise HTTPException(415, f"Use {content_type}.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise HTTPException(413, "Request exceeds the workstation limit.")
        data.extend(chunk)
    return bytes(data)


def append(stream, raw):
    try:
        events = parse(raw.decode(), streaming=True)
    except (ValueError, UnicodeError):
        raise HTTPException(
            422, "Invalid stream batch. Check format, encoding and event count."
        ) from None
    now = datetime.now(UTC).isoformat()
    with connect(True) as db:
        added = 0
        for e in events:
            body = e.model_dump_json(exclude_none=True)
            old = db.execute(
                "SELECT body FROM feed WHERE stream=? AND eid=?", (stream, e.id)
            ).fetchone()
            if old:
                if old["body"] != body:
                    raise HTTPException(409, "Event ID collision. Batch rolled back.")
                continue
            db.execute(
                "INSERT INTO feed(stream,eid,body,received) VALUES (?,?,?,?)",
                (stream, e.id, body, now),
            )
            added += 1
        count, size, rev = db.execute(
            "SELECT count(*),sum(length(cast(body as blob))+1),max(seq) FROM feed WHERE stream=?",
            (stream,),
        ).fetchone()
        if (
            count > MAX_EVENTS
            or size > MAX_BYTES
            or db.execute("SELECT count(distinct stream) FROM feed").fetchone()[0] > 32
        ):
            raise HTTPException(
                409, "Capacity reached. Archive and rotate the stream. Batch rolled back."
            )
        return {"added": added, "duplicates": len(events) - added, "count": count, "revision": rev}


class Save(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    raw: str = Field(min_length=1, max_length=MAX_BYTES)
    sample: bool
    budget: int = Field(7, ge=1, le=7)
    require_chain: bool = False
    status: Literal["Open", "Escalated", "Reviewed"]
    note: str = Field(max_length=1200)


def save_case(data, investigate):
    try:
        item = Save.model_validate_json(data)
        raw = item.raw.encode()
        item.note.encode()
    except (ValidationError, UnicodeError):
        raise HTTPException(422, "Invalid case, status or note.") from None
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Case too large.")
    report = investigate(raw, False, item.sample, True, item.budget, item.require_chain)
    outcome = report.get("outcome", "Withheld · " + report["state"])
    report.pop("memory", None)
    events = parse(item.raw)
    # Never keep an original sensor envelope or its raw query.
    canonical = "\n".join(e.model_dump_json(exclude_none=True) for e in events)
    if len(canonical.encode()) > MAX_BYTES:
        raise HTTPException(413, "Normalized case too large.")
    key = uuid4().hex
    with connect(True) as db:
        if db.execute("SELECT count(*) FROM memory").fetchone()[0] >= 1000:
            raise HTTPException(409, "Memory full. Remove an older snapshot first.")
        db.execute(
            "INSERT INTO memory VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                key,
                datetime.now(UTC).isoformat(),
                item.sample,
                events[0].service,
                report["case"],
                report["digest"],
                outcome,
                item.status,
                item.note,
                canonical,
                json.dumps(report),
            ),
        )
    return {"id": key, "state": report["state"]}


def recall(report, service, sample):
    if report["state"] != "complete" or not DB.exists():
        return []
    with connect() as db:
        matches = db.execute(
            """SELECT id,saved,status,outcome,digest FROM memory
          WHERE sample=? AND service=? AND txn=? ORDER BY saved DESC LIMIT 5""",
            (sample, service, report["case"]),
        ).fetchall()
    return [
        {
            "id": m["id"],
            "saved": m["saved"],
            "status": m["status"],
            "outcome": m["outcome"],
            "same": m["digest"] == report["digest"],
        }
        for m in matches
    ]


def routes(investigate):
    api = APIRouter(prefix="/api")

    @api.post("/live/{stream}")
    async def ingest(stream: Stream, request: Request):
        return await run_in_threadpool(append, stream, await read_body(request))

    @api.get("/live")
    def streams():
        with connect() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT stream,count(*) AS count,max(seq) AS revision,max(received) AS received FROM feed GROUP BY stream ORDER BY revision DESC"
                )
            ]

    @api.get("/live/{stream}")
    def snapshot(stream: Stream):
        with connect() as db:
            records = db.execute(
                "SELECT seq,body FROM feed WHERE stream=? ORDER BY seq", (stream,)
            ).fetchall()
        if not records:
            raise HTTPException(404, "Stream unavailable.")
        return {
            "raw": "\n".join(r["body"] for r in records),
            "revision": records[-1]["seq"],
            "sample": False,
        }

    @api.delete("/live/{stream}")
    def drop(stream: Stream, revision: int):
        with connect(True) as db:
            if (
                db.execute("SELECT max(seq) FROM feed WHERE stream=?", (stream,)).fetchone()[0]
                != revision
            ):
                raise HTTPException(409, "Stream changed. Pause forwarding and refresh.")
            db.execute("DELETE FROM feed WHERE stream=?", (stream,))
        return {"removed": True}

    @api.post("/memory")
    async def save(request: Request):
        return await run_in_threadpool(
            save_case, await read_body(request, "application/json", 2 * MAX_BYTES), investigate
        )

    @api.get("/memory")
    def memory():
        with connect() as db:
            return [dict(r) for r in db.execute(f"SELECT {FIELDS} FROM memory ORDER BY saved DESC")]

    @api.get("/memory/{key}")
    def reopen(key: str):
        with connect() as db:
            row = db.execute(
                f"SELECT {FIELDS},body,report FROM memory WHERE id=?", (key,)
            ).fetchone()
        if row is None:
            raise HTTPException(404, "Snapshot unavailable.")
        return {
            "raw": row["body"],
            "sample": bool(row["sample"]),
            "report": json.loads(row["report"]),
            "note": row["note"],
            "status": row["status"],
            "saved": row["saved"],
        }

    @api.delete("/memory/{key}")
    def forget(key: str):
        with connect(True) as db:
            if not db.execute("DELETE FROM memory WHERE id=?", (key,)).rowcount:
                raise HTTPException(404, "Snapshot unavailable.")
        return {"removed": True}

    return api
