"""Follow an explicitly selected JSON Lines export. Forward only to local Hellix."""

import argparse
import json
import re
import sys
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from .ingest import parse


def batches(file, follow=False, pause=time.sleep):
    chunk = []
    pending = b""
    size = 0
    while True:
        fragment = file.readline(1024 * 1024 + 1)
        pending += fragment
        if len(pending) > 1024 * 1024:
            raise ValueError("A line exceeded 1 MiB")
        if pending.endswith(b"\n") or (not fragment and not follow and pending):
            line = pending.strip()
            pending = b""
            if not line:
                continue
            row = json.loads(line)
            if (
                isinstance(row, dict)
                and "event_type" in row
                and row["event_type"] not in ("alert", "http")
                and "kind" not in row
            ):
                continue
            # Normalize first so unused headers and query strings stay out of the transport.
            for e in parse(line.decode(), streaming=True):
                raw = e.model_dump_json(exclude_none=True).encode()
                chunk.append(raw)
                size += len(raw) + 1
            if len(chunk) >= 128 or size >= 512 * 1024:
                yield b"\n".join(chunk)
                chunk = []
                size = 0
        elif not fragment:
            if chunk:
                yield b"\n".join(chunk)
                chunk = []
                size = 0
            if not follow:
                break
            pause(0.5)


def post(stream, body):
    if not re.fullmatch("[A-Za-z0-9_-]{1,48}", stream):
        raise ValueError("Invalid stream name")
    for attempt in range(4):
        http = HTTPConnection("127.0.0.1", 8731, timeout=10)
        try:
            http.request(
                "POST", "/api/live/" + stream, body, {"Content-Type": "application/x-ndjson"}
            )
            response = http.getresponse()
            result = json.loads(response.read(8192))
            if response.status != 200:
                raise RuntimeError(
                    f"Ingestion failed ({response.status}). Check input and stream capacity."
                )
            return result
        except (OSError, HTTPException):
            if attempt == 3:
                raise RuntimeError(
                    "Local workstation unavailable. Resume by rereading this file."
                ) from None
            time.sleep(2**attempt)
        finally:
            http.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stream")
    parser.add_argument("file", type=Path)
    parser.add_argument(
        "--follow", action="store_true", help="Continue at EOF on the same file handle."
    )
    args = parser.parse_args()
    try:
        with args.file.open("rb") as file:
            for batch in batches(file, args.follow):
                print(json.dumps(post(args.stream, batch)), flush=True)
    except (ValueError, OSError, RecursionError):
        sys.exit("Cannot read input. Check stream name, supported JSON Lines and file access.")
    except RuntimeError as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
