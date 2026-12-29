import asyncio
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse, PlainTextResponse, StreamingResponse

from . import (
    contact,
    domain,
    lineage,
    openrouter,
    protect,
    recovery,
    reliability,
    training_range,
    transparency,
)
from .activity import denial_windows
from .context import annotate as context_graph
from .detection import score_requests
from .ecosystem import formats
from .engine import ORDER, analyze
from .graph import build as evidence_graph
from .harness import journal, pipeline, providers
from .harness.run import investigate_case
from .ingest import parse
from .shape import score_shapes
from .trust import Registry, registry
from .uncertainty import annotate as uncertainty
from .workspace import MAX_BYTES, read_body, recall, routes

__all__ = ["MAX_BYTES", "app", "investigate"]

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="Cerberus Hellix", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.middleware("http")
async def local(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != f"http://{request.headers.get('host')}":
        return JSONResponse({"detail": "Use the local workstation origin."}, status_code=403)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        }
    )
    return response


@app.get("/api/demo", response_class=PlainTextResponse)
def demo():
    return (ROOT / "bench/demo.jsonl").read_bytes().decode("utf-8")


@app.get("/api/identity-demo", response_class=PlainTextResponse)
def identity_demo():
    return (ROOT / "bench/identity.jsonl").read_text(encoding="utf8")


@app.get("/api/context-demo", response_class=PlainTextResponse)
def context_demo():
    return (ROOT / "bench/context.jsonl").read_text(encoding="utf8")


@app.get("/api/select-demo", response_class=PlainTextResponse)
def select_demo():
    return (ROOT / "bench/select.jsonl").read_text(encoding="utf8")


@app.get("/api/contact-demo", response_class=PlainTextResponse)
def contact_demo():
    return (ROOT / "bench/contact.jsonl").read_text(encoding="utf8")


@app.get("/api/recovery-demo", response_class=PlainTextResponse)
def recovery_demo():
    return (ROOT / "bench/recovery.jsonl").read_text(encoding="utf8")


@app.get("/api/transparency-demo", response_class=PlainTextResponse)
def transparency_demo():
    return (ROOT / "bench/transparency.jsonl").read_text(encoding="utf8")


@app.get("/api/lineage-demo", response_class=PlainTextResponse)
def lineage_demo():
    return (ROOT / "bench/lineage.jsonl").read_text(encoding="utf8")


@app.get("/api/coordination-demo", response_class=PlainTextResponse)
def coordination_demo():
    return (ROOT / "bench/coordination.jsonl").read_text(encoding="utf8")


@app.get("/api/legitimacy-demo", response_class=PlainTextResponse)
def legitimacy_demo():
    return (ROOT / "bench/legitimacy.jsonl").read_text(encoding="utf8")


@app.get("/api/business-demo", response_class=PlainTextResponse)
def business_demo():
    return (ROOT / "bench/business.jsonl").read_text(encoding="utf8")


@app.get("/api/intent-demo", response_class=PlainTextResponse)
def intent_demo():
    return (ROOT / "bench/intent.jsonl").read_text(encoding="utf8")


def range_demo():
    return (ROOT / "bench/range.jsonl").read_text(encoding="utf8")


def prepare(raw, sample):
    source = pins = None
    try:
        records = parse(raw.decode("utf-8"))
    except UnicodeDecodeError:
        raise HTTPException(422, "Expected UTF-8 JSON Lines.") from None
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    if sample:
        source = {
            "R": range_demo,
            "Y": recovery_demo,
            "Z": transparency_demo,
            "N": lineage_demo,
            "O": coordination_demo,
            "L": legitimacy_demo,
            "B": business_demo,
            "T": intent_demo,
            "P": contact_demo,
            "V": select_demo,
            "C": context_demo,
            "I": identity_demo,
        }.get(records[0].id.split("-")[0], demo)
        allowed = {e.id: e for e in parse(source())}
        if any(allowed.get(e.id) != e for e in records):
            raise HTTPException(
                422, "Only original sample observations can use the demo collectors."
            )
    try:
        if sample and source in (
            range_demo,
            recovery_demo,
            transparency_demo,
            lineage_demo,
            coordination_demo,
            legitimacy_demo,
            business_demo,
            intent_demo,
        ):
            pins = {
                range_demo: "range",
                business_demo: "business",
                intent_demo: "intent",
                recovery_demo: "recovery",
                transparency_demo: "transparency",
                lineage_demo: "lineage",
                coordination_demo: "coordination",
                legitimacy_demo: "legitimacy",
            }[source]
            trust = Registry(
                json.loads((ROOT / f"bench/{pins}-collectors.json").read_text()), demo=True
            )
        else:
            trust = registry(sample)
    except (ValueError, OSError, TypeError, AttributeError):
        raise HTTPException(503, "Invalid local collector registry.") from None
    return records, trust, source, pins


def enrich(report, records, trust, source, pins, target, reads, unanimous, strategy, stages=None):
    sample = trust.demo
    if stages:
        stages.begin("behavior", len(records))
    report["behavior"] = evidence_graph(report["cases"])
    context_graph(records, report["cases"], trust)
    uncertainty(records, report["cases"], trust)
    reliability.annotate(records, report["cases"], trust)
    domain.annotate(records, report["cases"], trust)
    contact.annotate(records, report["cases"], trust)
    if stages:
        stages.end(report["behavior"]["links"] + report["behavior"]["steps"])
        stages.begin("intent", sum(e.intent is not None for e in records))
    lineage.annotate(records, report["cases"], trust)
    if not sample or source in (transparency_demo, recovery_demo):
        archives = {}
        report["transparency"] = transparency.annotate(
            records,
            report["cases"],
            trust,
            ROOT / f"bench/{pins}-log.jsonl" if sample else None,
            archives=archives,
        )
        report["recovery"] = recovery.investigate(
            records,
            report["cases"],
            trust,
            archives,
            ROOT / "bench/recovery" if sample else None,
            target,
            reads,
            unanimous,
            strategy=strategy,
        )
    if stages:
        stages.end(
            sum(len(c.get("intent", [])) for c in report["cases"])
            + sum(len(w["items"]) for w in report.get("recovery", []))
        )
        stages.begin("models", sum(e.kind == "request" for e in records))
    report["activity"] = denial_windows(report["cases"])
    scores, report["model"] = score_requests(records)
    shapes, report["model"]["shape"] = score_shapes(records)
    report["model"]["disagreements"] = sum(s["disagree"] for s in scores.values())
    for case in report["cases"]:
        case["signals"] = [scores[e["id"]] for e in case["events"] if e["id"] in scores]
        case["shape_scores"] = [
            {
                "id": e["id"],
                "score": shapes[e["id"]],
                "review": shapes[e["id"]] >= report["model"]["shape"]["threshold"],
            }
            for e in case["events"]
            if e["id"] in shapes
        ]
    if stages:
        stages.end(len(scores) + len(shapes))
    return report


def investigate(
    raw: bytes,
    lab: bool,
    sample=False,
    agent=False,
    budget=7,
    require_chain=False,
    target=None,
    reads=0,
    unanimous=False,
    strategy="legacy",
):
    records, trust, source, pins = prepare(raw, sample)
    if agent:
        try:
            report = investigate_case(records, trust, budget=budget, require_chain=require_chain)
            if report["state"] == "complete":
                report["memory"] = recall(report, records[0].service, sample)
            return report
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
    report = analyze(records, trust=trust)
    report["digest"] = sha256(raw).hexdigest()
    if lab:
        sources = sorted({e.source for e in records})
        baseline = {c["id"]: c["verdict"] for c in report["cases"]}
        trials = []
        for name, hidden in [
            ("All sources", []),
            *((f"Without {s}", [s]) for s in sources),
            ("Network only", [s for s in sources if s != "Network"]),
        ]:
            view = analyze(records, hidden, trust=trust) if hidden else report
            outcomes = {c["id"]: c["verdict"] for c in view["cases"]}
            counts = Counter(outcomes.values())
            trials.append(
                {
                    "name": name,
                    "counts": {v: counts[v] for v in ORDER},
                    "absent": len(baseline) - len(outcomes),
                    "changed": sum(baseline[k] != v for k, v in outcomes.items()),
                }
            )
        return {"trials": trials, "digest": report["digest"], "policy": report["policy"]}
    return enrich(report, records, trust, source, pins, target, reads, unanimous, strategy)


@app.post("/api/investigate")
async def run(
    request: Request,
    lab: bool = False,
    sample: bool = False,
    agent: bool = False,
    budget: int = 7,
    require_chain: bool = False,
    lookup_service: str | None = None,
    lookup_action: str | None = None,
    reads: int = 0,
    unanimous: bool = False,
    strategy: str = "legacy",
):
    if (
        strategy
        not in ("legacy", "balanced", "expensive", "urgent", "joint", "reserve", "recheck", "batch")
        or (strategy != "legacy" and not lookup_action)
        or (lookup_action and (agent or lab))
        or not 0 <= reads <= 3
        or bool(lookup_service) != bool(lookup_action)
        or (reads and not lookup_action)
    ):
        raise HTTPException(422, "Select a service, payment and zero to three reads")
    return await run_in_threadpool(
        investigate,
        await read_body(request),
        lab,
        sample,
        agent,
        budget,
        require_chain,
        (lookup_service, lookup_action) if lookup_action else None,
        reads,
        unanimous,
        strategy,
    )


app.include_router(routes(investigate))


@app.post("/api/rare")
async def rare_session(request: Request):
    from .rare_session import process

    data = await read_body(request, "application/json", 4000000)
    try:
        return await run_in_threadpool(process, data)
    except (ValueError, RecursionError):
        raise HTTPException(422, "Invalid flow session or assignment.") from None


capacity = BoundedSemaphore(2)


@app.get("/api/pipeline")
def capabilities():
    return {
        "version": pipeline.VERSION,
        "providers": [s for s in ("offline", "ollama", "cloud") if providers.configured(s)],
    }


@app.post("/api/pipeline")
async def pipeline_run(request: Request):
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "Investigation capacity reached. Retry after the current run.")
    try:
        body = await read_body(request, "application/json", pipeline.LIMIT)
        return await run_in_threadpool(pipeline.process, body)
    finally:
        capacity.release()


@app.post("/api/har")
async def har(request: Request):
    raw = await read_body(request, "application/json")
    try:
        return await run_in_threadpool(formats.convert_har, raw)
    except (
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        IndexError,
        OverflowError,
        RecursionError,
    ):
        raise HTTPException(
            422, "Invalid HAR 1.2 export. Check timestamps, service and sizes."
        ) from None


@app.get("/api/tool-demo")
def demo_tools():
    return json.loads((ROOT / "bench/ecosystem/replay.json").read_bytes())


@app.post("/api/pipeline/live")
async def stream_run(request: Request):
    body = await read_body(request, "application/json", pipeline.LIMIT)
    return stream_job(pipeline.process, body)


def stream_job(process, body):
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "Investigation capacity reached.")
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()

    def worker():
        def send(data):
            loop.call_soon_threadsafe(queue.put_nowait, data)

        try:
            result = process(body, send)
            send({"result": result})
        except HTTPException as exc:
            send({"error": exc.detail, "status": exc.status_code})
        except Exception:  # noqa: BLE001 - never stream stack traces or tool payloads
            send({"error": "Investigation unavailable.", "status": 503})
        finally:
            capacity.release()
            send(None)

    future = loop.run_in_executor(None, worker)

    async def stream():
        while (message := await queue.get()) is not None:
            yield json.dumps(message, allow_nan=False) + "\n"
        await future

    return StreamingResponse(stream(), media_type="application/x-ndjson")


app.include_router(openrouter.routes)
app.include_router(protect.routes)
app.include_router(training_range.routes)
app.get("/api/receipts")(journal.listing)
app.get("/api/receipts/{key}")(journal.load)
app.delete("/api/receipts/{key}")(journal.forget)

if (ROOT / "studio/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "studio/dist", html=True), name="studio")
