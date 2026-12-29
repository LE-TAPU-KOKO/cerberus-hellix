"""Verify native records with locally pinned collectors. Uploaded bytes never configure trust."""

import base64
import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, ConfigDict, Field

from .schema import Event, Fingerprint, Identity

ROOT = Path(__file__).resolve().parents[1]


class Collector(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    domain: Identity
    service: Identity
    source: Identity
    public_key: str
    log_head: Fingerprint | None = None
    lineage_suspended: bool = Field(default=False, strict=True)
    roots: tuple[Identity, ...] = Field(default=(), max_length=12)


def message(event: Event) -> bytes:
    data = event.model_dump(mode="json", exclude_none=True, exclude={"signature"})
    return b"hellix/event/v1\n" + json.dumps(
        data, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


class Registry:
    def __init__(self, config: dict, *, demo=False):
        self.demo = demo
        self.pins = {}
        used = set()
        for name, row in config.items():
            collector = Collector.model_validate(row)
            raw = base64.b64decode(collector.public_key, validate=True)
            if raw in used:
                raise ValueError("A collector key cannot represent multiple sources")
            self.pins[name] = (collector, Ed25519PublicKey.from_public_bytes(raw))
            used.add(raw)

    def verify(self, event):
        if not event.issuer and not event.signature:
            return "unsigned"
        if event.issuer not in self.pins:
            return "unknown issuer"
        pin, key = self.pins[event.issuer]
        if (pin.service, pin.source) != (event.service, event.source):
            return "wrong scope"
        try:
            key.verify(base64.b64decode(event.signature or "", validate=True), message(event))
        except (ValueError, InvalidSignature):
            return "invalid signature"
        return "verified"

    def domain(self, event):
        return self.pins[event.issuer][0].domain


def registry(demo=False):
    path = ROOT / ("bench/demo-collectors.json" if demo else ".hellix/collectors.json")
    return Registry(json.loads(path.read_text(encoding="utf8")) if path.exists() else {}, demo=demo)
