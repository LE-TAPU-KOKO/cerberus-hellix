"""Adaptive source selection with an optional, strictly local structured planner."""

import json
import os
from http.client import HTTPConnection, HTTPException


def priorities(observed):
    kinds = {e.kind for e in observed}
    if "block" in kinds or "clear" in kinds:
        return ["Audit", "Application", "Authorization"]
    if "effect" in kinds:
        return ["Authorization", "Application", "Gateway", "Review"]
    if "deny" in kinds or "action" in kinds:
        return ["Audit", "Application", "Authorization", "Gateway"]
    if "alert" in kinds:
        return ["Gateway", "Authorization", "Audit", "Application"]
    return ["Detection", "Audit", "Network", "Authorization"]


def local_choice(options, seen):
    # No URLs, log strings, identifiers, timestamps or tool arguments leave this process.
    request = {
        "model": os.environ["HELLIX_OLLAMA_MODEL"],
        "stream": False,
        "prompt": "Select one available evidence source to verify impact or find contradictions. "
        + json.dumps({"available": options, "observed_kinds": sorted({e.kind for e in seen})}),
        "format": {
            "type": "object",
            "properties": {"source": {"type": "string", "enum": options}},
            "required": ["source"],
            "additionalProperties": False,
        },
        "options": {"temperature": 0, "num_predict": 24},
    }
    connection = HTTPConnection("127.0.0.1", 11434, timeout=2)
    try:
        connection.request(
            "POST", "/api/generate", json.dumps(request), {"Content-Type": "application/json"}
        )
        res = connection.getresponse()
        if res.status != 200:
            raise ValueError("Provider unavailable")
        data = json.loads(json.loads(res.read(16384))["response"])
        if set(data) != {"source"} or data["source"] not in options:
            raise ValueError("Invalid selection")
        return data["source"]
    finally:
        connection.close()


def choose(remaining, observed, provider):
    options = list(
        dict.fromkeys([s for s in priorities(observed) if s in remaining] + sorted(remaining))
    )
    if provider and len(options) > 1:
        try:
            choice = provider(options, observed)
            if choice in options:
                return choice, "cloud model" if getattr(provider, "cloud", False) else "local model"
        except (
            OSError,
            HTTPException,
            TypeError,
            KeyError,
            ValueError,
            RuntimeError,
            RecursionError,
        ):
            return options[0], "fallback"
        return options[0], "fallback"
    return options[0], "offline"
