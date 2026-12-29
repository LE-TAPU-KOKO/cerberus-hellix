"""Fixed local rule packs and transaction-scoped evidence. No imported code."""

import base64
import re
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
from typing import Literal

from pydantic import Field

from ..schema import Fingerprint, Identity, IntentData
from ..transparency import digest
from ..trust import ROOT
from . import formats as fmt

BASE = ROOT / "bench/ecosystem"
LIMIT = 4 * 1024 * 1024
BINDINGS = {
    "otlp": "service + trace",
    "opa": "service + transaction",
    "zeek": "service + transaction",
    "suricata": "service + transaction",
}
MARKERS = {
    "HellixTrainingMarker": "training",
    "PrivateKeyHeader": "key_marker",
    "MacroProjectIndicator": "macro_marker",
}
NAMES = {
    "capa": "capa",
    "osquery": "osquery",
    "velociraptor": "Velociraptor",
    "otlp": "OpenTelemetry",
    "opa": "OPA",
    "suricata": "Suricata",
    "zeek": "Zeek",
    "webcheck": "Web Check",
    "trufflehog": "TruffleHog",
    "yara": "YARA-X",
}


class Attachment(IntentData):
    tool: Literal[
        "capa",
        "osquery",
        "velociraptor",
        "otlp",
        "opa",
        "suricata",
        "zeek",
        "webcheck",
        "trufflehog",
        "yara",
    ]
    event: Identity
    version: str = Field(
        default="unknown", pattern=r"^(unknown|[vV]?[0-9]{1,4}(\.[0-9]{1,5}){0,3})$"
    )
    content: str = Field(min_length=1, max_length=5592408)
    sha256: Fingerprint | None = None


@lru_cache(maxsize=1)
def rules():
    from sigma.rule import SigmaRule

    source = (BASE / "sigma.json").read_bytes()
    loaded = []
    for item in fmt.decode(source):
        rule = SigmaRule.from_dict(item).to_dict()
        check = rule["detection"]
        fmt.check(
            set(check) == {"selection", "condition"}
            and check["condition"] == "selection"
            and type(check["selection"]) is dict
            and check["selection"]
            and all(
                re.fullmatch("[a-z_-]+", key)
                and (type(v) is bool or (type(v) is list and all(type(n) is int for n in v)))
                for key, v in check["selection"].items()
            )
        )
        loaded.append(rule)
    fmt.check(len({item["id"] for item in loaded}) == len(loaded))
    return loaded, sha256(source).hexdigest()


@lru_cache(maxsize=1)
def scanner():
    import yara_x

    data = (BASE / "markers.yar").read_bytes()
    return yara_x.compile(data.decode()), sha256(data).hexdigest()


def scan(raw):
    compiled, pack = scanner()
    names = sorted(r.identifier for r in compiled.scan(raw).matching_rules)
    return {
        "sample": sha256(raw).hexdigest(),
        "matches": names,
        "pack": pack,
        **{MARKERS[k]: True for k in names if k in MARKERS},
    }


def extract(tool, raw, event):
    if tool == "yara":
        return scan(raw)
    text = raw.decode("utf-8-sig")
    if tool in ("zeek", "suricata"):
        return fmt.sensor(text, tool, event)
    if tool in ("osquery", "velociraptor"):
        return fmt.endpoint(text, tool)
    if tool in ("otlp", "opa"):
        return {"otlp": fmt.otlp, "opa": fmt.opa}[tool](text, event)
    return {"webcheck": fmt.webcheck, "capa": fmt.capa, "trufflehog": fmt.trufflehog}[tool](text)


def data_for(item):
    if item.tool == "yara":
        return base64.b64decode(item.content, validate=True)
    return item.content.encode()


def package(items, events):
    rows = []
    material = {}
    total = 0
    for index, item in enumerate(items):
        if item.event not in events:
            raise ValueError("Unbound report")
        event = events[item.event]
        issue = "Invalid encoding."
        try:
            raw = data_for(item)
            issue = "Attachment byte budget exceeded or file empty."
            total += len(raw)
            fmt.check(0 < len(raw) <= LIMIT and total <= LIMIT)
            issue = "SHA-256 mismatch."
            key = sha256(raw).hexdigest()
            fmt.check(item.sha256 is None or key == item.sha256)
            # Never count the same bytes twice or silently move them to another case.
            if key in material:
                issue = "The same file is linked to another event or format."
                fmt.check(material[key] == (item.event, item.tool))
                rows.append(
                    {
                        "slot": index + 1,
                        "tool": item.tool,
                        "event": item.event,
                        "state": "duplicate",
                    }
                )
                continue
            issue = (
                "Local file scanner unavailable."
                if item.tool == "yara"
                else "Unsupported export or mismatched event identifiers."
                if item.tool in BINDINGS
                else "Unsupported export. Check the selected format."
            )
            facts = extract(item.tool, raw, event)
            material[key] = (item.event, item.tool)
            rows.append(
                {
                    "slot": index + 1,
                    "tool": item.tool,
                    "event": item.event,
                    "state": "accepted",
                    "version": version("yara-x") if item.tool == "yara" else item.version,
                    "sha256": key,
                    "bytes": len(raw),
                    "binding": BINDINGS.get(item.tool, "operator linked"),
                    "facts": facts,
                }
            )
        except Exception:  # noqa: BLE001 - untrusted parsers must never echo evidence
            rows.append(
                {
                    "slot": index + 1,
                    "tool": item.tool,
                    "event": item.event,
                    "state": "rejected",
                    "issue": issue,
                }
            )
    return rows


def match(rule, observed):
    return all(
        any(
            item in expected if isinstance(expected, list) else item is expected
            for item in observed.get(field, {})
        )
        for field, expected in rule["detection"]["selection"].items()
    )


def analyze(items, selected, case):
    events = {e.id: e for e in selected}
    rows = package(items, events)
    fields = {}

    def record(key, value, refs):
        fields.setdefault(key, {}).setdefault(value, set()).update(refs)

    samples = {}
    endpoints = {}
    attack = set()
    file_slots = {}
    for row in rows:
        if row["state"] != "accepted":
            continue
        f = row["facts"]
        ref = row["event"]
        for code in f.get("statuses", []):
            record("sc-status", code, [ref])
        for key, value in f.items():
            if value is True:
                record(key, True, [ref])
        if f.get("sample"):
            samples.setdefault(f["sample"], set()).add(ref)
        for key in f.pop("hashes", []):
            endpoints.setdefault(key, set()).add(ref)
            file_slots.setdefault(key, set()).add(row["slot"])
        attack.update(f.get("techniques", []))
    shared = sorted(endpoints.keys() & samples.keys())
    shared_slots = {slot for sha in shared for slot in file_slots[sha]}
    for sha in shared:
        record("static_match", True, samples[sha])
        record("endpoint_match", True, endpoints[sha])
    denials = [d for d in selected if d.kind == "deny"]
    for e in selected:
        if e.kind == "response" and (m := re.match(r"^HTTP ([1-5][0-9]{2})(?: |$)", e.detail)):
            record("sc-status", int(m[1]), [e.id])
        if e.kind == "alert":
            record("sensor_alert", True, [e.id])
        if e.kind == "action":
            record("action", True, [e.id])
            for d in denials:
                if d.at < e.at:
                    record("deny_before_action", True, [e.id, d.id])
    if case["verification"]["conflicts"]:
        record("conflict", True, case["support"])
    hits = []
    try:
        pack, stamp = rules()
        status = {
            "state": "ready",
            "sha256": stamp,
            "rules": len(pack),
            "engine": version("pysigma"),
        }
        for rule in pack:
            if not match(rule, fields):
                continue
            where = rule["detection"]["selection"]
            ids = set()
            for field, expected in where.items():
                for value, refs in fields[field].items():
                    if value in expected if isinstance(expected, list) else value is expected:
                        ids.update(refs)
            tags = [tag[7:].upper() for tag in rule.get("tags", []) if tag.startswith("attack.t")]
            attack.update(tags)
            hits.append(
                {
                    "rule": rule["id"],
                    "title": rule["title"],
                    "level": rule["level"],
                    "recommendation": rule["description"],
                    "source": rule["logsource"],
                    "fields": list(where),
                    "slots": [
                        r["slot"]
                        for r in rows
                        if r["state"] == "accepted"
                        and (
                            any(r["facts"].get(field) is True for field in where)
                            or any(
                                code in where.get("sc-status", [])
                                for code in r["facts"].get("statuses", [])
                            )
                            or ("static_match" in where and r["facts"].get("sample") in shared)
                            or ("endpoint_match" in where and r["slot"] in shared_slots)
                        )
                    ],
                    "events": sorted(ids),
                    "techniques": tags,
                }
            )
    except Exception:  # noqa: BLE001 - the policy remains usable without optional detection
        hits = []
        status = {"state": "unavailable", "rules": 0}
    return {
        "schema": "hellix/tools/v1",
        "imports": rows,
        "sigma": status,
        "matches": hits,
        "techniques": sorted(attack),
        "shared_files": shared,
        "manifest": digest(rows),
    }


def finding(agent, ecosystem, profile):
    """Reptor finding JSON. Omit hostnames, paths, user content, detector names and raw IDs."""

    def ref(key):
        return "ref-" + sha256(key.encode()).hexdigest()[:16]

    notes = ["Policy references · " + ", ".join(map(ref, agent["citations"]))]
    notes += [
        "- " + m["title"] + " (" + m["level"] + ") · " + ", ".join(map(ref, m["events"]))
        for m in ecosystem["matches"]
    ]
    if ecosystem["sigma"]["state"] != "ready":
        notes.append("Detection rules unavailable. Local rule coverage is incomplete.")
    if ecosystem["imports"]:
        notes.append(
            "Operator-supplied reports are supporting context. Rejected reports were excluded."
        )
    notes.append("A rule match or capability alone cannot establish a successful attack.")
    return {
        "status": "in-progress",
        "data": {
            "title": ("Simulation · " if profile == "sample" else "")
            + "Hellix review · "
            + agent["outcome"],
            "summary": agent["summary"],
            "description": "\n\n".join(notes),
            "recommendation": "\n\n".join(
                [agent["next"], *[m["recommendation"] for m in ecosystem["matches"]]]
            ),
            "affected_components": [ref(agent["case"])],
            "references": [
                "https://attack.mitre.org/techniques/" + k.replace(".", "/") + "/"
                for k in ecosystem["techniques"]
            ],
        },
    }
