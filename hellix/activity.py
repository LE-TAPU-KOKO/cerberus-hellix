"""Cross-case review leads for signed denials. No effect on case verification."""

from collections import defaultdict, deque
from datetime import datetime, timedelta

WINDOW = timedelta(minutes=5)
MINIMUM = 5


def denial_windows(cases):
    groups = defaultdict(list)
    for case in cases:
        records = case["verification"]["records"]
        for event in case["events"]:
            if (
                event["kind"] == "deny"
                and records[event["id"]] == "verified"
                and event.get("principal")
                and event.get("operation")
            ):
                key = (event["service"], event["principal"], event["operation"])
                groups[key].append(event)
    results = []
    for (service, principal, operation), events in groups.items():
        # Each transaction contributes one denial, including when several collectors repeat it.
        seen = set()
        window = deque()
        peak = 0
        interval = None
        for at, _, e in sorted((datetime.fromisoformat(e["at"]), e["id"], e) for e in events):
            if e["transaction"] in seen:
                continue
            seen.add(e["transaction"])
            while window and at - window[0][0] > WINDOW:
                window.popleft()
            window.append((at, e))
            if len(window) > peak:
                peak = len(window)
                interval = (window[0][1], e)
        if peak >= MINIMUM:
            first, last = interval
            results.append(
                {
                    "service": service,
                    "principal": principal,
                    "operation": operation,
                    "count": peak,
                    "first": first["at"],
                    "last": last["at"],
                    "case": last["transaction"],
                    "id": last["id"],
                }
            )
    return sorted(results, key=lambda x: (-x["count"], x["service"], x["case"]))
