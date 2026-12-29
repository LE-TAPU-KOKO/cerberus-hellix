"""Uncertainty-aware signed login replay, entirely independent of the case policy."""

import json
from functools import lru_cache
from pathlib import Path

from .context import verify
from .selective import Channel, choose, entropy

# Hypothetical response quality. Never treat these assumptions as measured device properties.
CHECKS = (Channel("possession", 0.94, 0.008, 0.91), Channel("inventory", 0.76, 0.002, 0.98))


@lru_cache(maxsize=1)
def card():
    return json.loads((Path(__file__).resolve().parents[1] / "docs/select-card.json").read_text())


def vector(r):
    return [
        r["age_seconds"] <= 86400,
        r["age_seconds"] <= 60,
        r["privileged"],
        r["factor"] == "weak",
        r["binding"] == "mismatch",
        r["managed"] is False,
        r["compliant"] is False,
    ]


def decision(low, high):
    if low >= 0.5:
        return "review"
    if high < 0.05:
        return "low signal"
    return "undecided"


def plan(r):
    if r.get("state") != "verified":
        return {"status": "context unavailable"}
    if (
        r["factor"] == "unknown"
        or r["binding"] == "unknown"
        or r["managed"] is None
        or r["compliant"] is None
    ):
        return {"status": "incomplete features"}
    if not r["first"]:
        return {"status": "returning account"}
    model = card()
    z = model["bias"] + sum(w * float(x) for w, x in zip(model["weights"], vector(r), strict=True))
    band = model["bands"][sum(z >= v for v in model["edges"])]
    if band["n"] < 30:
        return {"status": "insufficient calibration"}
    p = band["prior"]
    # Hypothesis for weak-factor sessions. Independent possession may be harder to recover.
    options = (
        CHECKS if r["factor"] == "strong" else (Channel("possession", 0.94, 0.008, 0.55), CHECKS[1])
    )
    method = choose(p, options)
    gain = method.value(p)
    return {
        "status": "ready",
        "prior": p,
        "entropy": entropy(p),
        "lower": band["low"],
        "upper": band["high"],
        "support": band["n"],
        "method": method.name,
        "gain": gain,
        "recommend": gain > 0.01,
        "initial": decision(band["low"], band["high"]),
    }


def resolve(proposal, login, trust, selected):
    # Call only after a plan has been frozen. A missing or rejected reply leaves estimates unchanged.
    if proposal["status"] != "ready":
        return {**proposal, "final": "undecided"}
    result = {
        **proposal,
        "final": proposal["initial"],
        "after": proposal["prior"],
        "after_low": proposal["lower"],
        "after_high": proposal["upper"],
        "reply": "not requested",
    }
    if not selected:
        return result
    reply = login.check
    from .context import assess

    if assess(login, trust)["state"] != "verified":
        result["reply"] = "invalid request"
        return result
    state = verify(login, reply, trust)
    if state == "verified":
        if not login.device or not login.directory or trust.verify(login) != "verified":
            state = "invalid request"
        elif reply.method != proposal["method"]:
            state = "different method"
        elif len({trust.domain(e) for e in (login, login.directory, login.device, reply)}) < 4:
            state = "shared trust domain"
        elif reply.observed <= max(login.directory.issued, login.device.issued):
            state = "out of order"
    if state != "verified":
        result["reply"] = state
        return result
    check = next(c for c in CHECKS if c.name == reply.method)
    low, p, high = [check.update(proposal[k], reply.result) for k in ("lower", "prior", "upper")]
    result.update(
        reply=reply.result,
        issuer=reply.issuer,
        after=p,
        after_low=low,
        after_high=high,
        final=decision(low, high),
    )
    return result


def annotate(records, cases, trust):
    views = {c["id"]: c["graph"]["context"] for c in cases}
    for e in records:
        row = views[e.transaction].get(e.id)
        if row is None or not (e.directory or e.device):
            continue
        try:
            proposal = plan(row)
            row["selective"] = resolve(proposal, e, trust, proposal.get("recommend", False))
        except (OSError, ValueError, TypeError, IndexError, KeyError, ArithmeticError):
            row["selective"] = {"status": "calibration unavailable", "final": "undecided"}
