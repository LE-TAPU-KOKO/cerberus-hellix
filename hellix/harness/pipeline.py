"""Compose the existing verification and research stages into one bounded investigation."""

import argparse
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from time import monotonic
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, StrictBool, StrictInt, model_validator

from .. import rare_session, workspace
from ..ecosystem import analysis
from ..ecosystem.stages import Stages
from ..engine import analyze
from ..ingest import unique
from ..schema import Fingerprint, Identity, IntentData
from ..transparency import digest
from . import journal, specialists
from .providers import Planner
from .run import investigate_case

VERSION = "hellix/0.25"
LIMIT = 3 * workspace.MAX_BYTES


class Lookup(IntentData):
    service: Identity
    action: Identity
    reads: StrictInt = Field(default=2, ge=0, le=3)
    strategy: Literal[
        "legacy", "balanced", "expensive", "urgent", "joint", "reserve", "recheck", "batch"
    ] = "legacy"
    unanimous: StrictBool = False


class Job(IntentData):
    raw: str | None = None
    stream: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,48}$")
    revision: StrictInt | None = Field(default=None, gt=0, lt=2**63)
    expected: Fingerprint | None = None
    sample: StrictBool = False
    focus: Identity | None = None
    budget: StrictInt = Field(default=8, ge=1, le=8)
    require_chain: StrictBool = False
    provider: Literal["offline", "ollama", "cloud"] = "offline"
    remember: StrictBool = False
    artifacts: tuple[analysis.Attachment, ...] = Field(default=(), max_length=16)
    lookup: Lookup | None = None
    flows: rare_session.Session | None = None
    links: dict[Identity, Identity] = Field(default_factory=dict, max_length=4096)

    @model_validator(mode="after")
    def valid(self):
        if (self.raw is None) == (self.stream is None) or (self.stream is None) != (
            self.revision is None
        ):
            raise ValueError("Supply raw observations or a pinned stream")
        if self.stream is not None and self.sample:
            raise ValueError("Demo keys unavailable for live data")
        if self.links and not self.flows:
            raise ValueError("Flow transcript required")
        return self


def snapshot(job):
    if job.stream is not None:
        with workspace.connect() as db:
            rows = db.execute(
                "SELECT seq,body FROM feed WHERE stream=? ORDER BY seq", (job.stream,)
            ).fetchall()
        if not rows or rows[-1]["seq"] != job.revision:
            raise HTTPException(409, "Stream revision changed. Refresh the snapshot.")
        raw = "\n".join(r["body"] for r in rows).encode()
    else:
        raw = job.raw.encode()
    if len(raw) > workspace.MAX_BYTES:
        raise HTTPException(413, "Evidence exceeds 5 MiB.")
    if job.expected and sha256(raw).hexdigest() != job.expected:
        raise HTTPException(409, "Evidence changed. Refresh the snapshot.")
    return raw


def flow_sidecar(job, events):
    if not job.flows:
        return None, {}
    if (
        not set(job.links) <= {r.id for r in job.flows.population.rows}
        or not set(job.links.values()) <= events.keys()
    ):
        raise ValueError("Unknown evidence link")
    result = rare_session.run(job.flows)
    related = defaultdict(list)
    for key in result.get("review", []):
        if key in job.links:
            related[job.links[key]].append(key)
    result["linked_reviews"] = dict(related)
    result["binding"] = "operator supplied"
    return result, related


def run(job, notify=None):
    from ..api import enrich, prepare

    start = monotonic()
    stages = Stages(notify)
    stages.begin("intake", 1)
    raw = snapshot(job)
    records, trust, source, pins = prepare(raw, job.sample)
    events = {e.id: e for e in records}
    by_case = defaultdict(list)
    for e in records:
        by_case[e.transaction].append(e)
    if any(len({e.service for e in group}) != 1 for group in by_case.values()):
        raise HTTPException(
            422, "A transaction spans multiple services. Separate the evidence namespaces."
        )
    stages.end(len(records))
    stages.begin("policy", len(records))
    report = analyze(records, trust=trust)
    focus = job.focus or report["cases"][0]["id"]
    selected = by_case.get(focus)
    if not selected or len(selected) > 250:
        raise HTTPException(422, "Select a transaction containing 1–250 observations.")
    service = selected[0].service
    lookup = job.lookup
    target = None
    if lookup:
        target = (lookup.service, lookup.action)
        if service != lookup.service or (
            lookup.action in events and events[lookup.action].transaction != focus
        ):
            raise HTTPException(
                422, "Select an action in the focused case or an undelivered lead for this service."
            )
    stages.end(len(by_case))
    stages.begin("agent", len(selected))
    provider = Planner(job.provider)
    agent = investigate_case(
        selected,
        trust,
        budget=job.budget,
        require_chain=job.require_chain,
        provider=provider if provider.enabled else False,
    )
    stages.end(len(agent["trace"]))
    base = {
        "version": VERSION,
        "state": agent["state"],
        "profile": agent["profile"],
        "policy": report["policy"],
        "snapshot": sha256(raw).hexdigest(),
        "revision": job.revision,
        "case": focus,
        "service": service,
        "observations": len(records),
        "transactions": len(by_case),
        "agent": agent,
    }
    if agent["state"] != "complete":
        return {
            **base,
            "stages": stages.rows,
            "planner": provider.report(),
            "elapsed_ms": round((monotonic() - start) * 1000),
        }
    stages.begin("tools", len(job.artifacts))
    view = next(c for c in report["cases"] if c["id"] == focus)
    ecosystem = analysis.analyze(job.artifacts, selected, view)
    stages.end(len(ecosystem["matches"]))
    if job.flows:
        stages.begin("flows", len(job.flows.population.rows))
    flow, linked = flow_sidecar(job, events)
    if flow:
        stages.end(len(flow.get("review", [])))
    enrich(
        report,
        records,
        trust,
        source,
        pins,
        target,
        lookup.reads if lookup else 0,
        lookup.unanimous if lookup else False,
        lookup.strategy if lookup else "legacy",
        stages=stages,
    )
    stages.begin("review", len(by_case))
    recovery = report.get("recovery", [])
    check = next((r["check"] for r in recovery if "check" in r), None)
    if lookup and not check:
        raise HTTPException(422, "The action was absent from the verified service inventories.")
    activity = defaultdict(list)
    for row in report["activity"]:
        activity[row["case"]].append(row["id"])
    for case in report["cases"]:
        attached = check if check and check["id"] in events and case["id"] == focus else None
        case["brief"] = specialists.summarize(case, activity[case["id"]], linked, attached)
    tool_refs = sorted(
        {
            eid
            for hit in ecosystem["matches"]
            if hit["level"] != "informational"
            for eid in hit["events"]
        }
    )
    if tool_refs:
        view["brief"]["triggers"]["tools"] = tool_refs
        if view["brief"]["priority"] in ("Collect", "Recorded"):
            view["brief"]["priority"] = "Inspect"
    specialists.validate(agent, view, selected, trust)
    counts, queue = specialists.queue(report)
    brief = view["brief"]
    history = {
        "snapshots": workspace.recall(agent, service, job.sample),
        "receipts": journal.recent(job.sample, service, focus),
    }
    tasks = list(brief["triggers"])
    if agent["changes"]:
        tasks.append("stability")
    if history["receipts"] or history["snapshots"]:
        tasks.append("history")
    if check and check["id"] not in events:
        tasks.append("archive")
    follow = provider.follow_up(tasks, selected)
    coverage = specialists.coverage(report, flow)
    versions = {
        "path": report["model"].get("version"),
        "shape": report["model"]["shape"].get("version"),
        "behavior": report["behavior"].get("version"),
        "flow": flow and flow["model"],
    }
    issues = []
    if any(row["state"] == "rejected" for row in ecosystem["imports"]):
        issues.append("Some reports failed validation and were excluded. Check the Tools tab.")
    if ecosystem["sigma"]["state"] != "ready":
        issues.append("Sigma rule pack unavailable. No rule coverage for this run.")
    if any(
        m.get("state") in ("unavailable", "error")
        for m in (
            report["model"],
            report["model"]["shape"],
            report["behavior"],
            report["behavior"]["inductive"],
        )
    ):
        issues.append("One or more advisory models were unavailable.")
    if provider.status not in ("ready", "used", "offline"):
        issues.append("Requested planner unavailable. Deterministic choices used.")
    if any(not v.get("complete_window") for v in report.get("transparency", [])):
        issues.append("Evidence window incomplete or unverified.")
    if any(r["state"] != "accounted" for w in recovery for r in w["items"]):
        issues.append("Independent inventories contain unresolved leads.")
    if check and check["id"] not in events:
        issues.append("Undelivered lead checked separately. It cannot support this transaction.")
    if flow and flow["stage"] != "advisory only":
        issues.append("Flow session incomplete. Ranking excluded from review decisions.")
    insights = specialists.insights(view)
    support = {e.id for e in selected}
    if any(not set(item["ids"]) <= support for item in insights):
        raise ValueError("Invalid context reference")
    finding = analysis.finding(agent, ecosystem, base["profile"])
    stages.end(len(agent["citations"]))
    # Only compact policy outputs and trace metadata may enter the optional journal.
    receipt = {
        **base,
        "outcome": agent["outcome"],
        "stages": stages.rows,
        "tools_digest": digest(ecosystem),
        "rules": [h["rule"] for h in ecosystem["matches"]],
        "brief": brief,
        "insights": insights,
        "coverage": coverage,
        "counts": counts,
        "checks": view["verification"]["checks"],
        "next_checks": follow,
        "warnings": issues,
        "versions": versions,
        "planner": provider.report(),
        "trust": digest({k: pin.model_dump(mode="json") for k, (pin, _) in trust.pins.items()}),
        "context": digest(report),
        "flow_digest": digest([flow, job.links]) if flow else None,
        "lookup": job.lookup.model_dump(mode="json") if job.lookup else None,
        "recovery": {
            k: check[k] for k in ("id", "decision", "reason", "strategy", "reads", "audit_head")
        }
        if check
        else None,
        "elapsed_ms": round((monotonic() - start) * 1000),
    }
    receipt["digest"] = digest(receipt)
    result = {
        **receipt,
        "ecosystem": ecosystem,
        "finding": finding,
        "queue": queue,
        "decisions": [
            {k: c[k] for k in ("id", "service", "verdict", "reason", "next", "support")}
            for c in report["cases"]
        ],
        "memory": history,
        "flow": flow,
        "verification": view["verification"],
        "analysis": {k: view.get(k) for k in ("graph", "intent", "signals", "shape_scores")},
        "models": report["model"],
        "behavior": report["behavior"],
        "activity": report["activity"],
        "inventories": recovery,
        "transparency": report.get("transparency", []),
    }
    if job.remember:
        result["saved"] = journal.save(receipt)
    return result


def process(payload, notify=None):
    if len(payload) > LIMIT:
        raise HTTPException(413, "Oversized investigation.")
    try:
        job = json.loads(payload, object_pairs_hook=unique)
        if isinstance(job, dict) and isinstance(job.get("flows"), str):
            job["flows"] = json.loads(job["flows"], object_pairs_hook=unique)
            if not isinstance(job["flows"], dict):
                raise HTTPException(422, "Invalid transcript.")
        return run(Job.model_validate(job), notify)
    except (ValueError, RecursionError, OverflowError):
        raise HTTPException(
            422, "Invalid investigation, evidence binding or flow assignment."
        ) from None


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("job", type=Path)
    path = args.parse_args().job
    try:
        with path.open("rb") as handle:
            result = process(handle.read(LIMIT + 1))
        print(json.dumps(result, indent=2, allow_nan=False))
    except HTTPException as exc:
        args.error(exc.detail)
    except OSError:
        args.error("Cannot read job or local evidence.")


if __name__ == "__main__":
    main()
