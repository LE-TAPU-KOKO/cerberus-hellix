"""Quality gate for the supplementary reply only. Audit input is operator-local."""

import hashlib
import json
import math
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, model_validator

from .ingest import unique
from .uncertainty import decision

AUDIT = Path(__file__).resolve().parents[1] / ".hellix/verifier-audit.json"
WINDOW = 400


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: str = Field(pattern=r"^[a-f0-9]{64}$")
    token: str = Field(pattern=r"^[a-f0-9]{64}$")
    at: AwareDatetime
    available: AwareDatetime
    mark: StrictInt = Field(ge=0, le=1)
    reply: Literal["conflict", "consistent", "unavailable"]

    @model_validator(mode="after")
    def delayed(self):
        if self.available <= self.at:
            raise ValueError("Adjudication must follow login")
        return self


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


def scope(e, trust):
    claim = e.check
    pin = trust.pins[claim.issuer][0]
    return digest(e.service, claim.issuer, claim.method, pin.domain, pin.public_key)


def token(e):
    return digest(e.service, e.id)


class Audit:
    def __init__(self, rows=()):
        self.groups = defaultdict(list)
        seen = set()
        for row in rows:
            if row.token in seen:
                raise ValueError("Duplicate adjudication")
            seen.add(row.token)
            self.groups[row.scope].append(row)
        self.tokens = frozenset(seen)
        for group in self.groups.values():
            group.sort(key=lambda r: (r.available, r.token))

    def past(self, key, now, exclude):
        group = self.groups.get(key, [])
        end = bisect_left(group, now, key=lambda r: r.available)
        return [
            r
            for r in group[max(0, end - WINDOW) : end]
            if r.token != exclude and (now - r.at).total_seconds() <= 30 * 86400
        ]


def load(path):
    if path.stat().st_size > 32_000_000:
        raise ValueError("Audit archive too large")
    rows = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
    if not isinstance(rows, list):
        raise TypeError("Expected an audit array")
    return Audit(Observation.model_validate(r) for r in rows)


def interval(h, n):
    """Wilson 95% marginal interval, with exact endpoints for all/none."""
    z = 1.959964
    p = h / n
    mid = h + z * z / 2
    spread = z * math.sqrt(n * p * (1 - p) + z * z / 4)
    return (
        0 if not h else (mid - spread) / (n + z * z),
        1 if h == n else (mid + spread) / (n + z * z),
    )


def update(p, hit, false_alarm):
    if p in (0, 1):
        return p
    return p * hit / (p * hit + (1 - p) * false_alarm)


def gate(fixed, e, trust, audit):
    """Consume only the authenticated result returned by uncertainty.resolve."""
    base = {
        "after": fixed["prior"],
        "low": fixed["lower"],
        "high": fixed["upper"],
        "final": fixed["initial"],
        "support": 0,
        "used": False,
    }
    reply = fixed["reply"]
    if reply not in ("consistent", "conflict") or "issuer" not in fixed:
        return dict(base, status=reply)
    if audit is None:
        return dict(base, status="invalid local audit")
    history = audit.past(scope(e, trust), e.at, token(e))
    n = len(history)
    base.update(support=n)
    if not n:
        return dict(base, status="no prior audit")
    labels = [[r.reply for r in history if r.mark == i] for i in (0, 1)]
    if len(labels[0]) < 30 or len(labels[1]) < 10:
        return dict(base, status="insufficient audit")
    if interval(sum(r.reply != "unavailable" for r in history), n)[0] < 0.5:
        return dict(base, status="low availability")
    # Veto a rapid deterioration in recent conflict rates among audited background events.
    recent = labels[0][-40:]
    older = labels[0][:-40]
    if (
        len(older) >= 40
        and interval(recent.count("conflict"), len(recent))[0]
        > interval(older.count("conflict"), len(older))[1]
    ):
        return dict(base, status="recent drift")
    # Joint rates include unavailable observations, so response propensity may vary by class.
    (fl, fu), (hl, hu) = [interval(a.count(reply), len(a)) for a in labels]
    if (reply == "conflict" and hl <= fu) or (reply == "consistent" and hu >= fl):
        return dict(base, status="inconclusive audit")
    conservative = (hl, fu) if reply == "conflict" else (hu, fl)
    low = update(base["low"], hl, fu)
    high = update(base["high"], hu, fl)
    return {
        **base,
        "used": True,
        "status": "audit supported",
        "low": low,
        "high": high,
        "after": update(base["after"], *conservative),
        "final": decision(low, high),
    }


def annotate(records, cases, trust):
    views = {c["id"]: c["graph"]["context"] for c in cases}
    try:
        audit = Audit() if trust.demo or not AUDIT.exists() else load(AUDIT)
    except (ValueError, TypeError, OSError, RecursionError, OverflowError):
        audit = None
    for e in records:
        row = views[e.transaction].get(e.id, {})
        result = row.get("selective", {})
        if result.get("status") == "ready":
            result["quality"] = gate(result, e, trust, audit)
