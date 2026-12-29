"""Single-workstation, consented, bounded sessions and frozen investigation reports."""

import json
import secrets
import statistics
import threading
import time
from datetime import UTC, datetime
from hashlib import blake2s
from uuid import uuid4

import psutil
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from . import sensor, workspace
from .harness import pipeline
from .ingest import unique
from .schema import Event

MAX_GROUPS = 256
HISTORY = 25


def summarize(state):
    return {
        k: v
        for k, v in state.items()
        if k not in ("raw", "groups", "result", "series", "artifacts", "flows", "exercise")
    }


def save(state, result=None):
    with workspace.connect(True) as db:
        db.execute(
            "INSERT INTO captures(id,started,body) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body",
            (state["id"], state["started"], json.dumps(state)),
        )
        if result is not None:
            db.execute("UPDATE captures SET result=? WHERE id=?", (json.dumps(result), state["id"]))
        db.execute(
            "DELETE FROM captures WHERE id IN (SELECT id FROM captures WHERE (id LIKE 'range-%')=? ORDER BY started DESC LIMIT -1 OFFSET ?)",
            (state["id"].startswith("range-"), HISTORY),
        )


def frozen(state):
    rows = []
    groups = state["groups"]
    sizes = [g["bytes"] for g in groups]
    median = statistics.median(sizes) if sizes else 0
    mad = statistics.median(abs(x - median) for x in sizes) if sizes else 0
    for g in groups:
        if len(sizes) >= 8 and g["bytes"] > max(10_000_000, median + 12 * max(mad, median)):
            g["review"] = (
                "High volume compared with this session. Check for an expected update or transfer."
            )
        prefix = "Review: " + g["review"] + " " if g["review"] else ""
        metric = (
            f"{g['count']} packets, {g['bytes']} bytes"
            if state["mode"] == "packets"
            else f"{g['count']} connection observations"
        )
        event = Event(
            id=g["event"],
            transaction=g["case"],
            service=g["service"],
            at=datetime.fromtimestamp(g["first"], UTC),
            kind="flow",
            detail=prefix + f"{g['protocol']} port {g['port']} · " + metric,
        )
        rows.append((not bool(prefix), -g["bytes"], event.model_dump_json(exclude_none=True)))
    state["raw"] = "\n".join(row[2] for row in sorted(rows))
    state["reviews"] = sum(bool(g["review"]) for g in groups)
    return state


def state_for(mode, label, minutes):
    return {
        "id": uuid4().hex,
        "mode": mode,
        "label": label,
        "started": time.time(),
        "seconds": 0,
        "minutes": minutes,
        "status": "active",
        "count": 0,
        "bytes": 0,
        "excluded": 0,
        "dropped": None,
        "groups": [],
        "series": [],
        "reviews": 0,
    }


class Manager:
    def __init__(self):
        self.lock = threading.RLock()
        self.active = None
        self.end = threading.Event()
        self.thread = None

    def recover(self, doc):
        if doc["status"] == "active" and (not self.active or self.active["id"] != doc["id"]):
            doc["status"] = "interrupted"
            save(frozen(doc))
        return doc

    def listing(self):
        with self.lock:
            with workspace.connect() as db:
                rows = db.execute("SELECT body FROM captures ORDER BY started DESC").fetchall()
            history = [
                summarize(doc)
                for r in rows
                if (doc := self.recover(json.loads(r[0])))["status"] != "active"
            ]
            return {"active": self.view(), "sessions": history}

    def view(self):
        if self.active:
            doc = self.active
            return {
                **doc,
                "groups": [g.copy() for g in sorted(doc["groups"], key=lambda x: -x["last"])[:8]],
                "total": len(doc["groups"]),
            }

    def get(self, key):
        with self.lock:
            if self.active and self.active["id"] == key:
                raise HTTPException(409, "Stop monitoring before reviewing this session.")
            with workspace.connect() as db:
                row = db.execute("SELECT body,result FROM captures WHERE id=?", (key,)).fetchone()
            if not row:
                raise HTTPException(404, "Session unavailable.")
            doc = self.recover(json.loads(row[0]))
            if row[1]:
                doc["result"] = json.loads(row[1])
            return doc

    def delete(self, key):
        with self.lock:
            if self.active and self.active["id"] == key:
                raise HTTPException(409, "Use discard to stop and remove an active session.")
            with workspace.connect(True) as db:
                if not db.execute("DELETE FROM captures WHERE id=?", (key,)).rowcount:
                    raise HTTPException(404, "Session unavailable.")
            return {"deleted": True}

    def demo(self):
        from .api import demo

        with self.lock:
            if self.active:
                raise HTTPException(409, "Finish the live capture first.")
            doc = state_for("demo", "Refund simulation", 0)
            doc.update(status="simulation", raw=demo(), count=len(demo().splitlines()))
            save(doc)
            return doc

    def start(self, key, minutes):
        with self.lock:
            if self.active:
                raise HTTPException(409, "A session is already active.")
            device = None
            try:
                device = sensor.open_device(key)
                doc = state_for(device.mode, device.label, minutes)
                pending = []
                doc["dropped"] = device.read(lambda *row: pending.append(row))
            except (PermissionError, psutil.AccessDenied):
                if device:
                    device.close()
                raise HTTPException(
                    403, "Capture permission denied. Check permissions or select TCP connections."
                ) from None
            except (ValueError, psutil.Error, OSError, AttributeError):
                if device:
                    device.close()
                raise HTTPException(
                    422, "Sensor unavailable. Refresh the adapter list or select TCP connections."
                ) from None
            try:
                self.active = doc
                self.end = threading.Event()
                save(doc)
                self.thread = threading.Thread(
                    target=self.sample,
                    args=(doc, device, pending, self.end),
                    daemon=True,
                    name="protect",
                )
                self.thread.start()
                return self.view()
            except Exception:
                device.close()
                self.active = None
                raise

    def sample(self, doc, device, pending, end):
        groups = {}
        key = secrets.token_bytes(24)
        started = time.monotonic()
        recorded = checkpoint = 0

        def emit(peer, proto, port, incoming, size):
            token = (peer, proto, port)
            group = groups.get(token)
            if not group:
                if incoming:
                    doc["excluded"] += 1
                    return
                if len(groups) >= MAX_GROUPS:
                    doc["excluded"] += 1
                    return
                suffix = doc["id"][:12] + "-" + str(len(groups) + 1)
                review = ""
                if proto == "TCP" and port in (21, 23, 80, 110, 143):
                    review = (
                        "Port commonly used by plaintext services. Verify encryption in the app."
                    )
                group = {
                    "service": "peer-" + blake2s(peer, key=key, digest_size=6).hexdigest(),
                    "case": "NET-" + suffix,
                    "event": "F-" + suffix,
                    "protocol": proto,
                    "port": port,
                    "count": 0,
                    "bytes": 0,
                    "first": time.time(),
                    "review": review,
                }
                groups[token] = group
                doc["groups"].append(group)
                doc["reviews"] += int(bool(review))
            group["last"] = time.time()
            group["bytes"] += size
            group["count"] += 1
            doc["bytes"] += size
            doc["count"] += 1

        status = "stopped"
        try:
            with self.lock:
                for row in pending:
                    emit(*row)
                pending.clear()
            while not end.wait(0.04):
                batch = []
                dropped = device.read(lambda *row, target=batch: target.append(row))
                with self.lock:
                    for row in batch:
                        emit(*row)
                    doc["dropped"] = dropped
                    seconds = int(time.monotonic() - started)
                    if seconds > doc["seconds"]:
                        doc["series"] = (doc["series"] + [doc["count"] - recorded])[-60:]
                        recorded = doc["count"]
                        doc["seconds"] = seconds
                        if seconds >= doc["minutes"] * 60:
                            status = "limit"
                            break
                        if seconds - checkpoint >= 5:
                            save(doc)
                            checkpoint = seconds
        except Exception:  # noqa: BLE001 - freeze the last available observations on sensor failure
            status = "interrupted"
        finally:
            try:
                device.close()
            finally:
                with self.lock:
                    doc["seconds"] = max(1, round(time.monotonic() - started))
                    doc["status"] = status
                    try:
                        save(frozen(doc))
                    finally:
                        self.active = None

    def stop(self, key, discard=False):
        with self.lock:
            if not self.active or key != self.active["id"]:
                raise HTTPException(409, "Session changed. Refresh to see the latest state.")
            self.end.set()
            worker = self.thread
        worker.join(timeout=6)
        if worker.is_alive():
            raise HTTPException(503, "Still stopping the sensor. Check session status.")
        return self.delete(key) if discard else self.get(key)


manager = Manager()
routes = APIRouter(prefix="/api/protect")


@routes.get("")
def home():
    return {**manager.listing(), "sensors": sensor.options()}


@routes.get("/live")
def live():
    with manager.lock:
        return {"active": manager.view()}


@routes.get("/{key}")
def get(key: str):
    return manager.get(key)


async def payload(request):
    if (
        request.headers.get("x-hellix") != "protect"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
    ):
        raise HTTPException(403, "Use Protect on this workstation.")
    raw = await workspace.read_body(request, "application/json", 4096)
    try:
        data = json.loads(raw, object_pairs_hook=unique)
        if not isinstance(data, dict):
            raise TypeError()
        return data
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, "Invalid Protect request.") from None


def command(action, data):
    if action == "demo" and not data:
        return manager.demo()
    if action == "start":
        minutes = data.get("minutes", 30)
        if (
            data.get("consent") is True
            and isinstance(data.get("sensor"), str)
            and type(minutes) is int
            and minutes in (5, 15, 30, 60)
            and set(data) <= {"sensor", "minutes", "consent"}
        ):
            return manager.start(data["sensor"], minutes)
    key = data.get("id")
    if isinstance(key, str) and set(data) == {"id"}:
        if action == "delete":
            return manager.delete(key)
        if action in ("stop", "discard"):
            return manager.stop(key, action == "discard")
    raise HTTPException(422, "Choose a sensor and confirm the scope of monitoring.")


def investigate(data, notify):
    if not isinstance(data.get("id"), str) or set(data) - {"id", "provider", "focus"}:
        raise HTTPException(422, "Choose a saved session.")
    doc = manager.get(data["id"])
    compact = evaluate(doc, data, notify)
    with workspace.connect(True) as db:
        if not db.execute(
            "UPDATE captures SET result=? WHERE id=?", (json.dumps(compact), doc["id"])
        ).rowcount:
            raise HTTPException(409, "Session was deleted.")
    return compact


def evaluate(doc, data, notify):
    from .api import demo_tools

    if not doc["raw"]:
        raise HTTPException(422, "No activity was captured. Check the adapter and try again.")
    demo = doc["mode"] == "demo"
    focus = data.get("focus")
    if doc.get("exercise") and focus is None:
        focus = doc["exercise"]["focus"]
    if doc.get("portal"):
        focus = doc["portal"]["focus"]
    if focus is None and not demo:
        focus = json.loads(doc["raw"].splitlines()[0])["transaction"]
    job = {
        "raw": doc["raw"],
        "sample": demo,
        "budget": 8,
        "provider": data.get("provider", "offline"),
        "focus": focus,
        "artifacts": demo_tools()
        if demo and focus in (None, "HX-1042")
        else doc.get("artifacts", [])
        if focus == doc.get("exercise", {}).get("focus")
        else [],
        "flows": doc.get("flows"),
    }
    result = pipeline.process(json.dumps(job).encode(), notify)
    if result["state"] != "complete":
        raise HTTPException(422, "Incomplete investigation.")
    compact = {
        k: result[k]
        for k in (
            "version",
            "case",
            "snapshot",
            "decisions",
            "outcome",
            "brief",
            "ecosystem",
            "finding",
            "stages",
            "agent",
            "warnings",
            "next_checks",
            "planner",
            "digest",
            "counts",
            "queue",
            "elapsed_ms",
        )
    }
    if doc.get("exercise"):
        from .training_range import debrief

        compact["lesson"] = debrief(doc, result)
    return compact


@routes.post("/campus/{page}")
async def campus_page(page: str, request: Request):
    from .campus import handle

    return await run_in_threadpool(handle, page, await payload(request))


@routes.post("/analyze")
async def analyze(request: Request):
    from .api import stream_job

    return stream_job(investigate, await payload(request))


@routes.post("/{action}")
async def controls(action: str, request: Request):
    data = await payload(request)
    if action == "ask":
        from .companion import answer

        key = data.get("id")
        if key is not None and not isinstance(key, str):
            raise HTTPException(422, "Invalid session.")
        doc = await run_in_threadpool(manager.get, key) if key else None
        return await run_in_threadpool(answer, data, doc)
    return await run_in_threadpool(command, action, data)
