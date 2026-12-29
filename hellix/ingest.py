"""Accept one scoped capture or sensor export per import. All strings are data."""

import json
from datetime import UTC, datetime
from hashlib import sha256

from .schema import Event
from .shape import summarize

MAX_EVENTS = 10000


def path_only(value):
    return str(value).split("?", 1)[0].split("#", 1)[0][:240] or "/"


def external(row, line):
    if "uid" in row and "trans_depth" in row:
        tx = f"zeek:{row['uid']}:{int(row['trans_depth'])}"
        at = datetime.fromtimestamp(float(row["ts"]), UTC)
        host = row.get("id.resp_h") or row["host"]
        method, path, status = (
            row.get("method", "HTTP"),
            row.get("uri", "/"),
            row.get("status_code"),
        )
    else:
        tx = f"eve:{int(row['flow_id'])}:{int(row['tx_id'])}"
        at = row["timestamp"]
        host = row["dest_ip"]
        if row["event_type"] == "alert":
            yield Event(
                id=f"L{line}",
                transaction=tx,
                at=at,
                service=host,
                kind="alert",
                detail=row["alert"]["signature"],
            )
            return
        if row["event_type"] != "http":
            raise ValueError()
        http = row["http"]
        method, path, status = (
            http.get("http_method", "HTTP"),
            http.get("url", "/"),
            http.get("status"),
        )
    common = {"transaction": tx, "at": at, "service": host}
    if not isinstance(path, str):
        raise TypeError()
    yield Event(
        id=f"L{line}",
        kind="request",
        detail=f"{method} {path_only(path)}",
        shape=summarize(path),
        **common,
    )
    if status is not None:
        yield Event(
            id=f"L{line}.r", kind="response", detail=f"HTTP {int(status)} (log summary)", **common
        )


def unique(pairs):
    row = {}
    for key, val in pairs:
        if key in row:
            raise ValueError()
        row[key] = val
    return row


def parse(text: str, *, streaming=False) -> list[Event]:
    events = []
    seen = set()
    for i, line in enumerate(text.removeprefix("\ufeff").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line, object_pairs_hook=unique)
            if not isinstance(row, dict):
                raise TypeError()
            if "kind" in row:
                parsed = [Event.model_validate(row)]
            else:
                ref = (
                    sha256(json.dumps(row, sort_keys=True, allow_nan=False).encode()).hexdigest()
                    if streaming
                    else i
                )
                parsed = external(row, ref)
            for e in parsed:
                if e.id in seen and not streaming:
                    raise ValueError()
                e.model_dump_json().encode("utf-8")
                events.append(e)
                seen.add(e.id)
        except (ValueError, TypeError, KeyError, OverflowError, OSError, RecursionError):
            raise ValueError(f"Invalid, unsupported or duplicate evidence at line {i}.") from None
        if len(events) > MAX_EVENTS:
            raise ValueError(f"Reduce the file to {MAX_EVENTS:,} observations or fewer.")
    if not events:
        raise ValueError("No observations found.")
    return events
