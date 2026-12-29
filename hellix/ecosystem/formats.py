"""Extract a bounded set of facts from potentially sensitive tool exports."""

import json
import re
from datetime import timedelta
from hashlib import sha256
from urllib.parse import urlsplit

from pydantic import AwareDatetime, TypeAdapter

from ..ingest import unique
from ..schema import Event, Identity
from ..shape import summarize

TIME = TypeAdapter(AwareDatetime)
ID = TypeAdapter(Identity)
HASH = re.compile(r"[0-9a-fA-F]{64}")
TECH = re.compile(r"T[0-9]{4}(?:\.[0-9]{3})?")
METHODS = {"GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "CONNECT", "TRACE"}


def check(value):
    if not value:
        raise ValueError("Unsupported report")


def decode(text):
    def reject(_):
        raise ValueError("Non-finite number")

    return json.loads(text, object_pairs_hook=unique, parse_constant=reject)


def rows(text):
    try:
        data = decode(text)
    except json.JSONDecodeError:
        data = [decode(line) for line in text.splitlines() if line.strip()]
    items = data if isinstance(data, list) else [data]
    check(0 < len(items) <= 2048 and all(isinstance(i, dict) for i in items))
    return items


def fingerprint(value):
    check(isinstance(value, str) and HASH.fullmatch(value))
    return value.lower()


def har_events(data):
    """HAR 1.2. No headers, bodies, query values, path segments or credentials retained."""
    log = data["log"]
    entries = log["entries"]
    check(log["version"] == "1.2" and isinstance(entries, list) and 0 < len(entries) <= 2048)
    for i, item in enumerate(entries, 1):
        req = item["request"]
        method = req["method"].upper()
        url = req["url"]
        check(method in METHODS and isinstance(url, str) and len(url) <= 8192)
        parsed = urlsplit(url)
        check(parsed.scheme in ("http", "https") and parsed.hostname and parsed.username is None)
        service = ID.validate_python(parsed.hostname)
        at = TIME.validate_python(item["startedDateTime"])
        shape = summarize(url)
        check(shape is not None)
        common = {"transaction": f"har-{i}", "service": service}
        yield Event(id=f"H{i}", at=at, kind="request", detail=method + " /", shape=shape, **common)
        status = item["response"]["status"]
        check(type(status) is int and (status in (0, -1) or 100 <= status < 600))
        duration = item.get("time", -1)
        check(type(duration) in (int, float) and -1 <= duration <= 86400000)
        if status >= 100:
            yield Event(
                id=f"H{i}.r",
                at=at + timedelta(milliseconds=max(0, duration)),
                kind="response",
                detail=f"HTTP {status} (HAR summary)",
                **common,
            )


def convert_har(raw):
    events = list(har_events(decode(raw)))
    text = "\n".join(e.model_dump_json(exclude_none=True) for e in events)
    check(len(text.encode()) <= 5 * 1024 * 1024)
    return {
        "raw": text,
        "sha256": sha256(raw).hexdigest(),
        "events": len(events),
        "requests": sum(e.kind == "request" for e in events),
    }


def capa(text):
    obj = decode(text)
    meta = obj["meta"]
    sample = fingerprint(meta["sample"]["sha256"])
    check(
        meta["flavor"] == "static" and isinstance(obj["rules"], dict) and len(obj["rules"]) <= 2048
    )
    capabilities = set()
    techniques = set()
    for rule in obj["rules"].values():
        details = rule["meta"]
        check(isinstance(rule["matches"], list))
        if not rule["matches"] or details.get("lib") or details.get("capa/subscope-rule"):
            continue
        family = (details.get("namespace") or "").split("/")[0]
        capabilities.add(
            family
            if family
            in {
                "communication",
                "collection",
                "data-manipulation",
                "exfiltration",
                "persistence",
                "host-interaction",
                "anti-analysis",
                "linking",
                "load-code",
                "impact",
                "executable",
                "internal",
                "nursery",
                "targeting",
                "runtime",
                "discovery",
            }
            else "other"
        )
        for attack in details.get("att&ck", details.get("attack", [])):
            code = attack["id"]
            check(TECH.fullmatch(code))
            techniques.add(code)
    return {
        "sample": sample,
        "categories": sorted(capabilities),
        "techniques": sorted(techniques)[:24],
        "capability": bool(capabilities),
        "rules": len(obj["rules"]),
    }


def webcheck(text):
    headers = decode(text)
    check(isinstance(headers, dict) and 0 < len(headers) <= 256)
    keys = set()
    seen = set()
    for k, v in headers.items():
        check(re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", k) and k.lower() not in seen)
        seen.add(k.lower())
        check(isinstance(v, str) or (isinstance(v, list) and all(isinstance(i, str) for i in v)))
        if v:
            keys.add(k.lower())
    expected = {
        "x-content-type-options",
        "strict-transport-security",
        "content-security-policy",
        "referrer-policy",
    }
    check(
        keys
        & (
            expected
            | {
                "content-type",
                "server",
                "date",
                "cache-control",
                "content-length",
                "x-frame-options",
            }
        )
    )
    return {"missing": sorted(expected - keys), "posture_gap": bool(expected - keys)}


def trufflehog(text):
    data = rows(text)
    for r in data:
        check(
            type(r["Verified"]) is bool and isinstance(r["DetectorName"], str) and r["DetectorName"]
        )
    return {
        "findings": len(data),
        "detectors": len({r["DetectorName"] for r in data}),
        "secret": True,
        "reported_verified": sum(r["Verified"] for r in data),
    }


def endpoint(text, tool):
    data = rows(text)
    hashes = set()
    for row in data:
        if tool == "osquery":
            check(row["action"] in ("added", "removed", "snapshot"))
            file_hash = row["columns"]["sha256"]
        else:
            # Exported Velociraptor rows from a file collection containing a hash() result.
            file_hash = (
                row.get("SHA256") or row.get("Hashes", {}).get("SHA256") or row["Hash"]["SHA256"]
            )
        hashes.add(fingerprint(file_hash))
    return {"hashes": sorted(hashes), "files": len(hashes)}


def otlp(text, event):
    doc = decode(text)
    seen = set()
    failures = 0
    for resource in doc["resourceSpans"]:
        services = [
            a["value"]["stringValue"]
            for a in resource["resource"]["attributes"]
            if a["key"] == "service.name"
        ]
        check(services == [event.service])
        for scope in resource["scopeSpans"]:
            for span in scope["spans"]:
                trace, span_id = span["traceId"], span["spanId"]
                check(
                    re.fullmatch("[0-9a-fA-F]{32}", trace)
                    and int(trace, 16)
                    and re.fullmatch("[0-9a-fA-F]{16}", span_id)
                    and int(span_id, 16)
                )
                check(event.trace and event.trace.lower() == trace.lower())
                check(span_id.lower() not in seen)
                seen.add(span_id.lower())
                code = span.get("status", {}).get("code", 0)
                check(type(code) is int and code in (0, 1, 2))
                failures += int(code == 2)
    check(0 < len(seen) <= 2048)
    return {"spans": len(seen), "errors": failures, "trace_error": failures > 0}


def opa(text, event):
    decisions = rows(text)
    ids = set()
    denies = 0
    for r in decisions:
        decision = r["decision_id"]
        check(isinstance(decision, str) and decision and decision not in ids)
        ids.add(decision)
        check(
            r["input"]["service"] == event.service
            and r["input"]["transaction"] == event.transaction
        )
        check(type(r["result"]) is bool)
        denies += int(not r["result"])
    return {"decisions": len(ids), "denials": denies, "policy_denied": denies > 0}


# Only normalize explicit sensor metadata. Never classify user-controlled URLs by name.
CLASSES = {
    "89": "SQL injection",
    "79": "Cross-site scripting",
    "78": "OS command injection",
    "22": "Path traversal",
    "918": "Server-side request forgery",
    "611": "XML external entity",
}


def count(value):
    check(type(value) is int and 0 <= value < 2**64)
    return value


def sensor(text, tool, event):
    data = rows(text)
    alerts = 0
    statuses = []

    def response(code):
        check(100 <= count(code) <= 599)
        statuses.append(code)

    categories = set()
    for r in data:
        if tool == "suricata":
            check(r["event_type"] in ("alert", "http") and r["dest_ip"] == event.service)
            check(f"eve:{count(r['flow_id'])}:{count(r['tx_id'])}" == event.transaction)
            if r["event_type"] == "alert":
                alert = r["alert"]
                check(count(alert["signature_id"]) > 0)
                codes = alert.get("metadata", {}).get("cwe_id", [])
                for code in codes if isinstance(codes, list) else [codes]:
                    key = str(code).upper().removeprefix("CWE-")
                    if key in CLASSES:
                        categories.add("CWE-" + key + " · " + CLASSES[key])
                alerts += 1
            elif "status" in r["http"]:
                response(r["http"]["status"])
        else:
            check((r.get("id.resp_h") or r.get("host")) == event.service)
            check(isinstance(r["uid"], str) and r["uid"])
            check(f"zeek:{r['uid']}:{count(r['trans_depth'])}" == event.transaction)
            if "status_code" in r:
                response(r["status_code"])
    return {
        "records": len(data),
        "sensor_alert": alerts > 0,
        "http_errors": sum(code >= 500 for code in statuses),
        "statuses": sorted(set(statuses)),
        "reported_classes": sorted(categories),
    }
