"""Local conversion only. Never invoke a dissector on behalf of an HTTP client."""

import argparse
import csv
import hashlib
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from .ingest import path_only
from .schema import Event
from .shape import summarize

FIELDS = [
    "frame.number",
    "frame.time_epoch",
    "tcp.stream",
    "ip.dst",
    "http.request.method",
    "http.request.uri",
    "http.response.code",
    "http.request_in",
]


def transactions(rows, namespace):
    requests = {}
    for frame, epoch, stream, host, method, uri, status, ref in rows:
        at = datetime.fromtimestamp(float(epoch), UTC)
        key = f"{namespace}:{stream}:{frame}"
        if method:
            requests[(stream, frame)] = host
            yield Event(
                id=f"{namespace}:f{frame}",
                transaction=key,
                at=at,
                service=host or "unknown",
                kind="request",
                detail=f"{method} {path_only(uri)}",
                shape=summarize(uri),
            )
        elif status:
            matched = (stream, ref) in requests
            tx = f"{namespace}:{stream}:{ref}" if matched else key
            yield Event(
                id=f"{namespace}:f{frame}",
                transaction=tx,
                at=at,
                service=requests.get((stream, ref)) or "unknown",
                kind="response",
                detail=f"HTTP {status}" + ("" if matched else " (unmatched)"),
            )


def main():
    parser = argparse.ArgumentParser(
        description="Convert a trusted local IPv4 HTTP/1 capture to Hellix JSONL."
    )
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    exe = shutil.which("tshark") or r"C:\Program Files\Wireshark\tshark.exe"
    with args.capture.open("rb") as f:
        namespace = hashlib.file_digest(f, "sha256").hexdigest()[:16]
    cmd = [
        exe,
        "-n",
        "-r",
        str(args.capture.resolve()),
        "-Y",
        "ip && (http.request || http.response)",
        "-T",
        "fields",
        "-E",
        "occurrence=a",
        "-E",
        "aggregator=|",
    ]
    for field in FIELDS:
        cmd.extend(["-e", field])
    count = unmatched = 0
    with args.output.open("x", encoding="utf8") as out:
        try:
            with subprocess.Popen(
                cmd, stdout=subprocess.PIPE, text=True, encoding="utf8", errors="replace"
            ) as proc:
                try:
                    rows = csv.reader(proc.stdout, delimiter="\t", quoting=csv.QUOTE_NONE)
                    for event in transactions(checked(rows), namespace):
                        count += 1
                        unmatched += event.kind == "response" and event.service == "unknown"
                        out.write(event.model_dump_json() + "\n")
                    if proc.wait():
                        raise SystemExit("TShark failed. Check capture format.")
                finally:
                    if proc.poll() is None:
                        proc.kill()
            if not count:
                raise SystemExit(
                    "No visible IPv4 HTTP/1 observations. Encrypted traffic is unavailable."
                )
        except BaseException:
            out.close()
            args.output.unlink(missing_ok=True)
            raise
    print(
        f"{count} observations, {unmatched} unmatched responses. IPv4 HTTP/1 only.", file=sys.stderr
    )


def checked(rows):
    for row in rows:
        if len(row) != 8 or any("|" in row[i] for i in [4, 6, 7]) or (row[4] and row[6]):
            raise ValueError(
                "Multiple messages per frame or malformed record. Use a transaction log."
            )
        yield row


if __name__ == "__main__":
    main()
