"""Past-only measurement model and portable inference for the transfer experiment."""

import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import groupby
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "docs/domain-models.json"
FEATURES = (
    "first",
    "history",
    "gap",
    "place_rarity",
    "new_place",
    "place_known",
    "hour_rarity",
    "weekend",
    "local_sin",
    "local_cos",
    "device_known",
    "new_device",
    "device_rarity",
    "sharing",
)


def encode(rows):
    """Input is sorted (second since 2000-01-01, actor, place, device). No labels."""
    n = 0
    places, hours, devices, people = Counter(), Counter(), Counter(), Counter()
    last = {}
    visits = set()
    pairs = set()
    previous = None

    def rarity(count):
        return math.log((n + 1) / (count + 1)) / math.log(n + 2)

    for t, group in groupby(rows, key=lambda r: r[0]):
        if previous is not None and t < previous:
            raise ValueError("Chronological input required")
        previous = t
        batch = list(group)
        h = t // 3600 % 24
        angle = h * math.pi / 12
        for _, actor, place, device in batch:
            if not actor:
                raise ValueError("Missing principal")
            seen = people[actor]
            yield [
                not seen,
                min(1, math.log1p(seen) / 6),
                min(1, math.log1p(t - last[actor]) / 14) if seen else 0,
                rarity(places[place]) if place else 0,
                bool(seen and place and (actor, place) not in visits),
                bool(place),
                rarity(hours[h]),
                (t // 86400 + 5) % 7 >= 5,
                math.sin(angle),
                math.cos(angle),
                bool(device),
                bool(seen and device and (actor, device) not in pairs),
                rarity(devices[device]) if device else 0,
                min(1, math.log1p(devices[device]) / 6) if device else 0,
            ]
        for _, actor, place, device in batch:
            n += 1
            people[actor] += 1
            last[actor] = t
            hours[h] += 1
            if place:
                visits.add((actor, place))
                places[place] += 1
            if device:
                pairs.add((actor, device))
                devices[device] += 1


def intervene(x, offset=0, hide=False):
    """Change sensor outputs only. Keep ordering and canonical time features fixed."""
    y = x.copy()
    angle = math.pi * offset / 12
    a, b = math.cos(angle), math.sin(angle)
    y[:, 8] = x[:, 8] * a + x[:, 9] * b
    y[:, 9] = x[:, 9] * a - x[:, 8] * b
    if hide:
        y[:, 10:] = 0
    return y


def predict(card, x):
    if card["features"] != list(FEATURES):
        raise ValueError("Feature mismatch")
    if not card["weights"]:
        return x[:, 3], x[:, 3:4]
    hidden = []
    scores = []
    for w, b, v, c in card["weights"]:
        h = np.tanh(x @ np.asarray(w, dtype=np.float32).T + np.asarray(b, dtype=np.float32))
        z = h @ np.asarray(v, dtype=np.float32).T + c[0]
        hidden.append(h)
        scores.append(1 / (1 + np.exp(-z[:, 0])))
    result = np.mean(scores, axis=0)
    if not np.isfinite(result).all() or not math.isfinite(card["cutoff"]):
        raise ValueError("Invalid model")
    return result, np.hstack(hidden)


@lru_cache(maxsize=1)
def primary():
    return json.loads(MODEL.read_text())["joint"]


def annotate(records, cases, trust):
    views = {c["id"]: c["graph"]["context"] for c in cases}
    sites = defaultdict(list)
    for e in records:
        row = views[e.transaction].get(e.id)
        if row is not None and trust.verify(e) == "verified":
            sites[e.service].append((e, row))
    for events in sites.values():
        events.sort(key=lambda p: p[0].at)
        try:
            card = primary()
            x = np.asarray(
                list(
                    encode(
                        (
                            int(e.at.replace(microsecond=0).timestamp()) - 946684800,
                            e.principal,
                            e.origin_group,
                            e.origin,
                        )
                        for e, _ in events
                    )
                ),
                dtype=np.float32,
            )
            score, _ = predict(card, x)
            alt, _ = predict(card, intervene(x, -5, True))
            for i, (_, row) in enumerate(events):
                row["transfer"] = {
                    "score": float(score[i]),
                    "cutoff": card["cutoff"],
                    "first": bool(x[i, 0]),
                    "flag": bool(score[i] > card["cutoff"]),
                    "alternate": float(alt[i]),
                }
        except (OSError, KeyError, ValueError, TypeError, IndexError, ArithmeticError):
            continue
