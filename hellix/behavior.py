"""Causal account histories and a portable inference path for shadow evaluation."""

import hashlib
import json
from collections import defaultdict
from functools import lru_cache
from itertools import groupby
from pathlib import Path

import numpy as np

HISTORY = 8
VOCAB = 18
PAD = VOCAB
MODELS = Path(__file__).resolve().parents[1] / ".hellix/models/behavior-v1"
BINS = ["first observation", "up to 1 min", "1 min to 1 h", "1 h to 24 h", "over 24 h"]


def token(gap, new, shared):
    if gap is None:
        return int(shared)
    if gap <= 0:
        raise ValueError("Events must be in chronological order")
    bucket = (gap > 60) + (gap > 3600) + (gap > 86400)
    return 2 + 4 * bucket + 2 * int(new) + int(shared)


def explain(code):
    return {
        "gap": BINS[0 if code < 2 else 1 + (code - 2) // 4],
        "novel": code >= 2 and (code - 2) % 4 >= 2,
        "shared": bool(code % 2),
        "cold": code < 2,
    }


class Timeline:
    """Each instance belongs to one service and one principal namespace."""

    def __init__(self):
        self.previous = {}
        self.origins = set()
        self.owner = {}
        self.histories = {}
        self.now = None

    def advance(self, second, batch):
        if self.now is not None and second <= self.now:
            raise ValueError("Unsorted or split timestamp")
        self.now = second
        result = []
        for actor, devices in batch.items():
            prior = self.previous.get(actor)
            gap = None if prior is None else second - prior
            new = any((actor, x) not in self.origins for x in devices)
            shared = any(x in self.owner and self.owner[x] != actor for x in devices)
            code = token(gap, new, shared)
            context = self.histories.get(actor, bytes([PAD]) * HISTORY)
            result.append((actor, context + bytes([code])))
        for actor, row in result:
            self.previous[actor] = second
            self.histories[actor] = row[1:]
            for x in batch[actor]:
                self.origins.add((actor, x))
                if self.owner.setdefault(x, actor) != actor:
                    self.owner[x] = None
        return result


def observations(events):
    """Input sorted tuples of second, account, origin and integer label mask."""
    timeline = Timeline()
    for second, rows in groupby(events, key=lambda x: x[0]):
        batch = defaultdict(set)
        flags = defaultdict(int)
        for _, actor, device, bits in rows:
            batch[actor].add(device)
            flags[actor] |= bits
        for actor, row in timeline.advance(second, batch):
            yield second, actor, row, flags[actor]


def gru(x, weights):
    # PyTorch GRU gate order is reset, update, candidate.
    h = np.zeros((len(x), weights["weight_hh_l0"].shape[1]), dtype=np.float32)
    for col in x.T:
        i = weights["embedding"][col] @ weights["weight_ih_l0"].T + weights["bias_ih_l0"]
        p = h @ weights["weight_hh_l0"].T + weights["bias_hh_l0"]
        ir, iz, inn = np.split(i, 3, axis=1)
        hr, hz, hn = np.split(p, 3, axis=1)
        r = 1 / (1 + np.exp(-ir - hr))
        z = 1 / (1 + np.exp(-iz - hz))
        h = z * h + (1 - z) * np.tanh(inn + r * hn)
    return h @ weights["head"].T + weights["offset"]


def predict(rows, weights):
    current = rows[:, -1]
    scores = {
        "novelty": ((current >= 2) & ((current.astype(int) - 2) % 4 >= 2)).astype(float),
        "frequency": weights["frequency"][current],
        "transition": weights["transition"][rows[:, -2], current],
    }
    logits = gru(rows[:, :-1], weights).astype(np.float64)
    scores["gru"] = np.logaddexp.reduce(logits, axis=1) - logits[np.arange(len(rows)), current]
    return scores


@lru_cache(maxsize=1)
def load_bundle():
    model = MODELS / "weights.npz"
    if not model.is_file():
        return None
    meta = json.loads((MODELS / "card.json").read_text(encoding="utf8"))
    if (
        meta["sha256"] != hashlib.sha256(model.read_bytes()).hexdigest()
        or meta["history"] != HISTORY
    ):
        raise ValueError("Behavior artifact mismatch")
    with np.load(model, allow_pickle=False) as data:
        return dict(data), meta
