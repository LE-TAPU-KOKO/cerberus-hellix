"""Numeric summaries of visible request targets. Never persist the query string."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import unquote, urlsplit

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

Count = Annotated[int, Field(ge=0, le=32768)]

BASE = Path(__file__).resolve().parents[1] / ".hellix" / "models" / "shape-v2"


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    path_bytes: Count
    query_bytes: Count
    parameters: Count
    longest_value: Count
    distinct: Count
    escaped: Count
    digits: Count
    letters: Count
    spaces: Count
    separators: Count
    other: Count
    depth: Count


def summarize(value: str):
    try:
        value = value.split("#", 1)[0]
        if value.lower().startswith(("http://", "https://")):
            url = urlsplit(value)
            value = url.path + "?" + url.query
        if len(value) > 8192 or not value.startswith("/"):
            return None
        path, _, query = value.partition("?")
        text = unquote(query.replace("+", " "))
        fields = query.split("&") if query else []
        return Shape(
            path_bytes=len(path.encode()),
            query_bytes=len(query.encode()),
            parameters=len(fields),
            longest_value=max((len(x.partition("=")[2]) for x in fields), default=0),
            distinct=len(set(text)),
            escaped=query.count("%"),
            digits=sum(c.isdigit() for c in text),
            letters=sum(c.isalpha() for c in text),
            spaces=sum(c.isspace() for c in text),
            separators=sum(c in "/:.,-_&=" for c in text),
            other=sum(not c.isalnum() and not c.isspace() and c not in "/:.,-_&=" for c in text),
            depth=path.count("/"),
        )
    except ValueError:
        return None


def vector(shape):
    return tuple(getattr(shape, k) for k in Shape.model_fields)


def reference(samples):
    matrix = np.unique(np.asarray(samples), axis=0)
    return [
        np.quantile(col, [0.1, 0.25, 0.5, 0.75, 0.9], method="nearest").tolist() for col in matrix.T
    ]


def drift(samples, profile):
    if not samples:
        return {"state": "no data"}
    matrix = np.unique(np.asarray(samples), axis=0)
    if len(matrix) < 50:
        return {"state": "insufficient data", "groups": len(matrix)}
    shifts = {}
    for name, col, entry in zip(Shape.model_fields, matrix.T, profile, strict=True):
        shifts[name] = max(abs(float((col <= cut).mean()) - base) for cut, base in entry)
    return {
        "state": "shift detected" if max(shifts.values()) > 0.25 else "within tolerance",
        "groups": len(matrix),
        "features": dict(sorted(shifts.items(), key=lambda pair: -pair[1])[:3]),
    }


@lru_cache(maxsize=1)
def load_shape():
    if not (BASE / "manifest.json").exists():
        return None
    import lightgbm as lgb

    card = json.loads((BASE / "manifest.json").read_text(encoding="utf8"))
    path = BASE / "shape.txt"
    if (
        card["fields"] != list(Shape.model_fields)
        or hashlib.sha256(path.read_bytes()).hexdigest() != card["sha256"]
    ):
        raise ValueError("Invalid shape bundle")
    return lgb.Booster(model_file=str(path)), card


def score_shapes(events):
    data = {
        e.id: vector(e.shape)
        for e in events
        if e.kind == "request" and e.shape and e.shape.query_bytes
    }
    try:
        bundle = load_shape()
        if bundle is None:
            return {}, {"state": "unavailable"}
        model, card = bundle
        values = (
            model.predict(np.array(list(data.values()), dtype=np.float32), num_threads=2)
            if data
            else []
        )
        if not np.isfinite(values).all():
            raise ValueError("Invalid predictions")
        scores = {k: float(v) for k, v in zip(data, values, strict=True)}
        return scores, {
            "drift": drift(list(data.values()), card["reference"]),
            "state": "ready",
            "version": card["version"],
            "scored": len(scores),
            "threshold": card["threshold"],
            "review": sum(s >= card["threshold"] for s in scores.values()),
        }
    except Exception:  # noqa: BLE001 - isolate native detector failures from the verifier
        return {}, {"state": "error"}
