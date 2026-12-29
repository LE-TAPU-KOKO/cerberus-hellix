"""Fictional offline exercises. No sensor, browser, external file or payment access."""

import base64
import json
from hashlib import sha256

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from . import protect, rare_session
from .trust import ROOT

routes = APIRouter(prefix="/api/range")
ROOMS = {
    "bank": ("Nova Bank", {"regular": "BA", "stopped": "BB", "override": "BC", "dispute": "BD"}),
    "shop": ("Orbit Market", {"browse": "SA", "skip": "SB", "gate": "SC", "receipt": "SD"}),
    "files": ("Parcel", {"note": "FA", "match": "FB", "different": "FC", "alone": "FD"}),
    "access": ("Keyline", {"known": "1", "team": "2", "recent": "3", "gap": "4", "revoked": "5"}),
    "office": (
        "Atlas Finance",
        {
            "callback": "L1",
            "aligned": "L2",
            "scope": "L3",
            "shared": "L5",
            "absent": "L8",
            "parent": "O1",
            "mutual": "O2",
            "dependent": "O3",
        },
    ),
    "lab": ("Relay Lab", {"learn": "FX"}),
}


def check(ok):
    if not ok:
        raise HTTPException(422, "Select a supported exercise, action and evidence set.")


def population():
    # Independent numeric rows. Labels stay outside the training population.
    rows = {}
    truth = {}
    for i in range(512):
        key = f"F{i:03}"
        v = sha256(key.encode()).digest()
        rare = v[0] < 24
        truth[key] = rare
        rows[key] = {
            "id": key,
            "sent": (11500 if rare else 350) + v[1] * 7 + i,
            "received": (1 if rare else 450) + v[2],
            "ms": (3 if rare else 80) + v[3] % 50 + i / 1000,
            "packets": (70 if rare else 4) + v[4] % 19,
        }
    return rows, truth


def practice(labels):
    check(
        type(labels) is list and len(labels) in (0, 4, 8) and all(type(i) is bool for i in labels)
    )
    rows, truth = population()
    transcript = {
        "population": {"pilot": 8, "rows": list(rows.values())},
        "rounds": [],
        "seed": "d" * 64,
    }

    def run():
        return rare_session.run(rare_session.Session.model_validate(transcript))

    result = run()
    for offset in range(0, len(labels), 4):
        reply = dict(zip(result["requested"], labels[offset : offset + 4], strict=True))
        transcript["rounds"].append({"assignment": result["assignment"], "labels": reply})
        result = run()
    if len(labels) < 8:
        return {
            "batch": [
                {**rows[key], "reason": reason}
                for key, reason in zip(result["requested"], result["reasons"], strict=True)
            ]
        }
    # Reveal reference labels only after training and locking the cohort.
    transcript["audit_seed"] = "b" * 64
    audit = run()
    transcript["audit"] = {
        "assignment": audit["assignment"],
        "labels": {i: truth[i] for i in audit["requested"]},
    }
    return transcript


def attachments(code, refs):
    if not code.startswith("F") or code == "FX":
        return []
    sample = (ROOT / "bench/ecosystem/replay.json").read_bytes()
    capa, yara, endpoint = json.loads(sample)[:3]
    content = b"Parcel training notes" if code == "FA" else base64.b64decode(yara["content"])
    event = f"R-{code}-2"
    if event not in refs:
        return []
    out = [{**yara, "event": event, "content": base64.b64encode(content).decode()}]
    if code != "FA":
        out.append({**capa, "event": event})
    if code in ("FB", "FC"):
        if code == "FC":
            endpoint["content"] = json.dumps(
                {
                    "action": "added",
                    "columns": {"sha256": sha256(b"Different document").hexdigest()},
                }
            )
        out.append({**endpoint, "event": event})
    return out


def prepare(data):
    from . import api

    check(set(data) <= {"room", "choice", "amount", "omit", "labels"})
    room = data.get("room")
    choice = data.get("choice")
    check(isinstance(room, str) and room in ROOMS)
    title, options = ROOMS[room]
    check(isinstance(choice, str) and choice in options)
    code = options[choice]
    amount = data.get("amount", 10000)
    check(type(amount) is int and amount in (1000, 10000))
    if room == "bank":
        code += str(amount)
    if room == "access":
        source = api.contact_demo
        focus = "CONTACT-" + code
    elif room == "office":
        source = api.legitimacy_demo if code[0] == "L" else api.coordination_demo
        focus = f"STEP-{code[0]}-1-{code[1]}"
    else:
        source = api.range_demo
        focus = "SIM-" + code
    lines = source().splitlines()
    target = [i for i, row in enumerate(lines) if json.loads(row)["transaction"] == focus]
    # Preserve all earlier session signals for sequence validation.
    prior = lines[: target[0]] if room == "office" else []
    scope = [lines[i] for i in target]
    omitted = data.get("omit", [])
    allowed = {json.loads(s)["id"] for s in scope}
    check(
        type(omitted) is list
        and all(isinstance(x, str) and x in allowed for x in omitted)
        and len(omitted) == len(set(omitted)) < len(allowed)
    )
    included = [s for s in scope if json.loads(s)["id"] not in omitted]
    raw = "\n".join(prior + included)
    events, trust, _, _ = api.prepare(raw.encode(), True)
    preview = [
        {
            "id": e.id,
            "source": e.source,
            "kind": e.kind,
            "at": e.at.isoformat(),
            "detail": e.detail,
            "verification": trust.verify(e),
            "principal": e.principal,
            "operation": e.operation,
            "domain": trust.domain(e) if trust.verify(e) == "verified" else None,
        }
        for e in events
        if e.transaction == focus
    ]
    settings = {
        "room": room,
        "choice": choice,
        "focus": focus,
        "omit": omitted,
        "prior": len(prior),
    }
    if room == "bank":
        settings["amount"] = amount
    doc = protect.state_for("demo", title, 0)
    doc.update(
        id="range-" + doc["id"],
        status="simulation",
        raw=raw,
        count=len(events),
        exercise=settings,
        artifacts=attachments(code, allowed - set(omitted)),
    )
    if room == "lab":
        labels = data.get("labels", [])
        check(type(labels) is list and len(labels) == 8)
        doc["flows"] = practice(labels)
    else:
        check(data.get("labels", []) == [])
    return doc, preview


def debrief(doc, result):
    exercise = doc["exercise"]
    room = exercise["room"]
    agent = result["agent"]
    base = {
        "headline": result["outcome"],
        "reason": agent["summary"],
        "refs": agent["citations"],
        "checks": result["verification"]["checks"],
        "conflicts": result["verification"]["conflicts"],
    }
    if result["case"] != exercise["focus"]:
        return base
    if room == "access":
        context = result["analysis"]["graph"]["context"]
        key = next(iter(context))
        contact = context[key]["contact"]
        base.update(
            headline=contact["decision"].capitalize(),
            reason=contact["reason"],
            refs=[key],
            contact=contact,
        )
    if room == "office":
        controls = result["brief"]["controls"]
        if controls:
            layer = (
                "coordination"
                if exercise["choice"] in ("parent", "mutual", "dependent")
                else "legitimacy"
            )
            steps = controls[0]["steps"]
            step = next((s for s in steps if s["check"] == layer), None)
            if step:
                base.update(
                    headline=step["decision"].capitalize(),
                    reason=step["reason"],
                    refs=[controls[0]["id"]],
                    steps=steps,
                    layer=layer,
                )
                if layer == "coordination":
                    base["graph"] = result["analysis"]["intent"][0][layer].get("graph")
    if room == "files":
        tools = result["ecosystem"]
        hits = [x for x in tools["imports"] if x["state"] == "accepted"]
        yara = next((x for x in hits if x["tool"] == "yara"), None)
        if not yara:
            base.update(
                headline="No scan", reason="File evidence is missing or the scanner is unavailable."
            )
        elif tools["shared_files"]:
            base.update(
                headline="File linked",
                reason="The training marker and the endpoint record share a file digest. Execution remains unverified.",
            )
        elif yara["facts"]["matches"]:
            base.update(
                headline="Marker only",
                reason="The file has a training marker. No matching endpoint digest was supplied.",
            )
        else:
            base.update(
                headline="No marker",
                reason="The local marker rules found no match. These rules cannot establish file safety.",
            )
    if room == "lab":
        flow = result["flow"]
        _, truth = population()
        labels = {k: v for r in doc["flows"]["rounds"] for k, v in r["labels"].items()}
        correct = sum(truth[k] == label for k, label in labels.items())
        base.update(
            headline=f"{correct} / 8 labels",
            reason="The model ranked a separate population. Independent audit labels determine whether suggestions can be released.",
            score={
                "correct": correct,
                "answers": [{"id": k, "label": v, "expected": truth[k]} for k, v in labels.items()],
                "held": flow["held"],
                "candidates": flow["candidates"],
                "review": len(flow["review"]),
                "audit": len(doc["flows"]["audit"]["labels"]),
                "release": flow["assessment"]["release"],
            },
        )
    return base


def replay(data, notify):
    doc, _ = prepare(data)
    with protect.manager.lock:
        if protect.manager.active:
            raise HTTPException(409, "Finish live monitoring before running a simulation.")
    result = protect.evaluate(doc, {}, notify)
    with protect.manager.lock:
        if protect.manager.active:
            raise HTTPException(409, "Live monitoring started. Simulation was discarded.")
        protect.save(doc, result)
    return {"id": doc["id"], "report": result}


def timeline(doc, events):
    return {
        "events": events,
        "prior": doc["exercise"]["prior"],
        "attachments": len(doc["artifacts"]),
        "snapshot": sha256(doc["raw"].encode()).hexdigest(),
    }


@routes.post("/preview")
async def preview(request: Request):
    return timeline(*await run_in_threadpool(prepare, await protect.payload(request)))


def resume_saved(data):
    """Reopen the exact exercise without adding a run or changing the Protect focus."""
    key = data.get("id")
    check(set(data) == {"id"} and isinstance(key, str) and key.startswith("range-"))
    doc = protect.manager.get(key)
    exercise = doc["exercise"]
    config = {
        "room": exercise["room"],
        "choice": exercise["choice"],
        "amount": exercise.get("amount", 10000),
        "omit": exercise["omit"],
        "labels": [v for r in doc.get("flows", {}).get("rounds", []) for v in r["labels"].values()],
    }
    stored, events = prepare(config)
    if any(stored.get(k) != doc.get(k) for k in ("raw", "artifacts", "flows")):
        raise HTTPException(409, "The training material has changed. Start a new simulation.")
    result = doc["result"]
    if result["case"] != exercise["focus"]:
        result = protect.evaluate(stored, {}, None)
    baseline = result
    if config["omit"]:
        stored, events = prepare({**config, "omit": []})
        baseline = protect.evaluate(stored, {}, None)
    return {
        "config": config,
        "receipt": {"id": key, "report": result},
        "preview": timeline(stored, events),
        "baseline": baseline["lesson"]["headline"],
    }


@routes.post("/resume")
async def resume(request: Request):
    return await run_in_threadpool(resume_saved, await protect.payload(request))


@routes.post("/labels")
async def labels(request: Request):
    data = await protect.payload(request)
    check(
        set(data) == {"labels"} and type(data["labels"]) is list and len(data["labels"]) in (0, 4)
    )
    return await run_in_threadpool(practice, data["labels"])


@routes.post("/run")
async def run(request: Request):
    from .api import stream_job

    return stream_job(replay, await protect.payload(request))
