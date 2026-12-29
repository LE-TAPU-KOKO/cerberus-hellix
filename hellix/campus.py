"""Local role check and access-log IDS. Never contacts an external resource."""

import secrets
import time
from datetime import UTC, datetime
from threading import RLock

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from .schema import Event

PAGES = {
    "timetable": ("My timetable", "student", "Monday 09:00 · Computer networks"),
    "library": ("My library", "student", "Two books on loan"),
    "marks": ("Grade editor", "staff", None),
    "exams": ("Exam papers", "staff", None),
    "records": ("Student records", "staff", None),
}
WINDOW = 60
RULE = "IDS-01"
TITLE = "Suspected unauthorized access"
WHY = (
    "One student session received access denials for three different staff pages within 60 seconds."
)
NEXT = "Check the account permissions and ask the student whether the links were expected. Review staff access logs for any successful reads."
_lock = RLock()
_sessions = {}


def detect(rows):
    """First supporting triplet per service and actor. Retries do not inflate counts."""
    windows = {}
    for row in sorted(rows, key=lambda r: r["when"]):
        if row["status"] != 403 or row["scope"] != "staff":
            continue
        key = (row["service"], row["actor"])
        seen = windows.setdefault(key, {})
        seen[row["resource"]] = row
        current = [r for r in seen.values() if 0 <= row["when"] - r["when"] <= WINDOW]
        if len(current) >= 3:
            return sorted(current, key=lambda r: r["when"])
    return []


def view(run):
    rows = run["rows"]
    hits = detect(rows)
    return dict(
        token=run["token"],
        rows=rows.copy(),
        rule=RULE,
        title=TITLE if hits else None,
        why=WHY if hits else None,
        refs=[r["id"] for r in hits],
        seconds=round(hits[-1]["when"] - hits[0]["when"], 1) if hits else None,
    )


def finish(run):
    from .protect import save, state_for

    doc = state_for("portal", "Campus portal", 0)
    v = view(run)
    rows = v["rows"]
    events = []
    case = "C-" + doc["id"][:10]
    for row in rows:
        prefix = row["id"]
        at = datetime.fromtimestamp(row["when"], UTC)
        common = dict(
            at=at,
            service=row["service"],
            principal=row["actor"],
            transaction=case + "-" + prefix,
            resource=row["resource"],
        )
        events.append(
            Event(
                **common,
                id=prefix + "-request",
                kind="request",
                detail="POST /api/protect/campus/" + row["resource"],
            )
        )
        events.append(
            Event(
                **common,
                id=prefix,
                kind="response",
                detail=f"HTTP {row['status']} · {row['label']}",
            )
        )
        if v["refs"] and prefix == v["refs"][-1]:
            events.append(
                Event(
                    **common,
                    id=RULE,
                    kind="alert",
                    detail=f"{TITLE}. {WHY} Evidence: {', '.join(v['refs'])}.",
                )
            )
    doc.update(
        started=run["start"],
        status="complete",
        reviews=int(bool(v["refs"])),
        count=len(events),
        seconds=int(time.time() - run["start"]),
        raw="\n".join(e.model_dump_json(exclude_none=True) for e in events),
        portal={k: v[k] for k in ["title", "refs", "why", "seconds", "rule"]},
    )
    doc["portal"]["focus"] = case + "-" + (v["refs"] or [rows[-1]["id"]])[-1]
    save(doc)
    return doc


def handle(page, data):
    now = time.time()
    with _lock:
        for token, run in list(_sessions.items()):
            if now - run["start"] > 900:
                del _sessions[token]
        if page == "begin" and not data:
            if len(_sessions) >= 64:
                raise HTTPException(429, "Too many open exercises.")
            token = secrets.token_urlsafe()
            _sessions[token] = dict(start=now, token=token, rows=[])
            return view(_sessions[token])
        token = data.get("token")
        if set(data) != {"token"} or not isinstance(token, str) or token not in _sessions:
            raise HTTPException(409, "Session unavailable. Start a new check.")
        run = _sessions[token]
        if page == "finish" and run["rows"]:
            doc = finish(run)
            del _sessions[token]
            return doc
        if page == "close":
            del _sessions[token]
            return {"closed": True}
        if page not in PAGES or len(run["rows"]) >= 32:
            raise HTTPException(422, "Choose a page or finish the current check.")
        label, scope, content = PAGES[page]
        allowed = scope == "student"
        status = 200 if allowed else 403
        run["rows"].append(
            dict(
                when=now,
                actor="student",
                service="campus.local",
                resource=page,
                scope=scope,
                label=label,
                status=status,
                id=f"WEB-{len(run['rows']) + 1:02}",
            )
        )
        return JSONResponse(
            {**view(run), "message": content if allowed else "Access denied · Staff only"},
            status_code=status,
            headers={"Cache-Control": "no-store"},
        )
