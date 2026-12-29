"""Causal bipartite temporal GNN. Observed IDs only index state, never model inputs."""

import hashlib
import json
import math
from collections import defaultdict, deque
from functools import lru_cache
from itertools import groupby
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[1] / ".hellix/models/inductive-v1"
K = 6
WIDTH = 11
VOCAB = 5
BLOCK = 512


def scale(n):
    return min(1.0, math.log1p(n) / 12)


class Node:
    __slots__ = ("degree", "mail", "time", "visits")

    def __init__(self):
        self.time = None
        self.visits = self.degree = 0
        self.mail = deque(maxlen=K)

    def fields(self, t):
        return (
            scale(self.visits),
            scale(self.degree),
            scale(t - self.time) if self.time is not None else 1.0,
        )

    def read(self, t, out):
        for i, (stamp, message) in enumerate(reversed(self.mail)):
            out[i] = (1.0, scale(t - stamp), *message)


def symbol(peer, repeat):
    if repeat:
        return 0
    return 1 + int(peer.visits > 0) + int(peer.visits > 1) + int(peer.visits >= 8)


class Stream:
    def __init__(self):
        self.left = defaultdict(Node)
        self.right = defaultdict(Node)
        self.links = {}
        self.last = None

    def step(self, t, pairs, x, y):
        if self.last is not None and t <= self.last:
            raise ValueError("Group each timestamp exactly once in increasing order.")
        self.last = t
        updates = defaultdict(list)
        for i, (user, origin) in enumerate(pairs):
            a, b = self.left[user], self.right[origin]
            seen = self.links.get((user, origin), 0)
            for j, (here, peer) in enumerate(((a, b), (b, a))):
                here.read(t, x[i, j])
                y[i, j] = symbol(peer, seen)
                # Messages carry the state of the opposite endpoint at interaction time.
                msg = (float(j), *here.fields(t), *peer.fields(t), float(bool(seen)), scale(seen))
                updates[here].append(msg)
        for pair in pairs:
            self.links[pair] = self.links.get(pair, 0) + 1
        for node, messages in updates.items():
            node.visits += len(messages)
            node.degree += sum(1 for row in messages if not row[-2])
            node.time = t
            # No input-order or identifier tie breaker.
            node.mail.extend((t, msg) for msg in sorted(messages))


def encode(events):
    """Chronologically ordered (second, account, origin, truth bit) observations."""
    stream = Stream()
    n = len(events)
    x = np.zeros((n, 2, K, WIDTH), dtype=np.float32)
    y = np.zeros((n, 2), dtype=np.int64)
    times = np.empty(n, dtype=np.int64)
    truth = np.zeros(n, dtype=np.int8)
    start = 0
    for t, group in groupby(events, key=lambda r: r[0]):
        pairs = {}
        for _, u, o, label in group:
            pairs[u, o] = max(pairs.get((u, o), -1), label)
        end = start + len(pairs)
        stream.step(t, pairs, x[start:end], y[start:end])
        times[start:end] = t
        truth[start:end] = list(pairs.values())
        start = end
    return x[:start], y[:start], times[:start], truth[:start]


def represent(x, w):
    """Portable version of the trained message, attention and update layers."""
    valid = x[..., 0] > 0
    h = np.tanh(x @ w["message.weight"].T + w["message.bias"])
    logits = (h @ w["attention.weight"].T)[..., 0]
    logits -= np.logaddexp(0.0, w["decay"]) * x[..., 1]
    alpha = np.exp(np.where(valid, logits, -100) - logits.max(axis=-1, keepdims=True)) * valid
    alpha /= np.maximum(alpha.sum(axis=-1, keepdims=True), 1e-12)
    pooled = (alpha[..., None] * h).sum(axis=-2)
    state = np.concatenate([pooled, h[:, :, 0]], axis=-1)
    return np.tanh(state @ w["update.weight"].T + w["update.bias"])


def head(w):
    return np.vstack((w["out.weight"].T, w["out.bias"])).astype(np.float64)


def limits(scores, group):
    return [
        float(np.quantile(scores[group == i], 0.99, method="higher"))
        if (group == i).any()
        else None
        for i in range(2)
    ]


def blocks(times):
    i = 0
    while i < len(times):
        end = min(i + BLOCK, len(times))
        while end < len(times) and times[end] == times[end - 1]:
            end += 1
        yield slice(i, end)
        i = end


def probabilities(features, params):
    logits = features @ params
    p = np.exp(logits - logits.max(axis=-1, keepdims=True))
    return p / p.sum(axis=-1, keepdims=True)


def loss(p, y, mask):
    actual = np.take_along_axis(p, y[..., None], axis=-1)[..., 0]
    return -(np.log(np.maximum(actual, 1e-15)) * mask).sum(axis=1) / np.maximum(1, mask.sum(axis=1))


class RetentionGuard:
    """Constrain proposed heads on an isolated, fixed development sample."""

    def __init__(self, w, x, y, relative=0.05):
        state = represent(x, w)
        self.z = np.concatenate((state, np.ones((*state.shape[:2], 1))), axis=-1)
        self.mask = x[:, :, 0, 0] > 0
        self.targets = y
        self.baseline = self.evaluate(head(w))
        self.limit = self.baseline * (1 + relative)
        self.constrained = 0
        self.peak = self.baseline

    def evaluate(self, params):
        values = loss(probabilities(self.z, params), self.targets, self.mask)
        return float(values[self.mask.any(1)].mean())

    def project(self, params, anchor):
        value = self.evaluate(params)
        if value > self.limit or not np.isfinite(value):
            self.constrained += 1
            for scale in (0.75, 0.5, 0.25, 0.125, 0.0):
                candidate = anchor + scale * (params - anchor) if scale else anchor.copy()
                value = self.evaluate(candidate)
                if value <= self.limit:
                    params = candidate
                    break
            else:
                raise ValueError("Invalid source anchor")
        self.peak = max(self.peak, value)
        return params


def run(x, y, times, w, thresholds, *, adapt=False, local=False, guard=None):
    """No truth input. Return scores, decisions and adaptation diagnostics."""
    mask = x[:, :, 0, 0] > 0
    # 0 returning, 1 new actor with known peer, 2 neither endpoint previously seen.
    group = np.where(mask[:, 0], 0, np.where(mask[:, 1], 1, 2))
    anchor = head(w)
    params = anchor.copy()
    history = deque(maxlen=8)
    scores = np.zeros(len(y))
    flags = np.zeros(len(y), dtype=bool)
    steps = 0
    for span in blocks(times):
        state = represent(x[span], w)
        z = np.concatenate([state, np.ones((*state.shape[:2], 1))], axis=-1)
        p = probabilities(z, params)
        current = loss(p, y[span], mask[span])
        category = group[span]
        scores[span] = current
        for i in (0, 1):
            cutoff = thresholds[i]
            if local and history:
                pool = np.concatenate([h[i] for h in history])
                if len(pool) >= 128:
                    cutoff = np.quantile(pool, 0.99, method="higher")
            flags[span] |= (category == i) & (current > cutoff)
        history.append([current[category == i] for i in (0, 1)])
        if adapt and mask[span].any():
            # Delayed self-supervision updates only the prediction head, after all scores.
            active = mask[span]
            grad = z[active].T @ (p[active] - np.eye(VOCAB)[y[span][active]]) / active.sum()
            grad += 0.04 * (params - anchor)
            params -= 0.25 * grad / max(1.0, np.linalg.norm(grad))
            delta = params - anchor
            params = anchor + delta / max(1.0, np.linalg.norm(delta) / 1.5)
            if guard is not None:
                params = guard.project(params, anchor)
            steps += 1
    return scores, flags, group, params, steps


@lru_cache(maxsize=1)
def load():
    path = BASE / "graph.npz"
    if not path.is_file():
        return None
    meta = json.loads((BASE / "card.json").read_text(encoding="utf8"))
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("Inductive model mismatch")
    with np.load(path, allow_pickle=False) as data:
        return dict(data), meta["thresholds"]


def stream_scores(events, weights, thresholds, adaptive):
    """Map duplicate events to the same timestamped edge score."""
    keys = {}
    for t, a, b in events:
        keys.setdefault((t, a, b), len(keys))
    if not keys:
        return {}
    x, y, t, _ = encode([(s, a, b, 0) for s, a, b in keys])
    score, flag, group, _, _ = run(x, y, t, weights, thresholds, adapt=adaptive, local=adaptive)
    return {key: (float(score[i]), bool(flag[i]), int(group[i])) for key, i in keys.items()}


def backoff(rows, weights, thresholds, adaptive=False):
    # A missing cohort must never turn into a shared "unknown" node.
    exact = stream_scores([(t, a, b) for t, a, b, c in rows], weights, thresholds, adaptive)
    cohorts = stream_scores(
        [(t, a, c) for t, a, b, c in rows if c is not None], weights, thresholds, adaptive
    )
    for t, a, b, c in rows:
        primary = exact[t, a, b]
        fallback = cohorts.get((t, a, c))
        if primary[2] == 2 and fallback is not None and fallback[2] == 1:
            yield primary, fallback, True
        else:
            yield primary, primary, False


def annotate(series, by_tx):
    """Recompute per service from signed records in this snapshot only."""
    report = {"state": "unavailable", "scored": 0, "abstained": 0, "cohort": 0}
    if not series:
        report["state"] = "no history"
        return report
    bundle = load()
    if bundle is None:
        return report
    from datetime import datetime

    services = defaultdict(list)
    for _, events in series:
        for e in events:
            services[e["service"]].append(e)
    staged = []
    for entries in services.values():
        rows = [
            (
                int(datetime.fromisoformat(e["at"]).timestamp()),
                e["principal"],
                e["origin"],
                e.get("origin_group"),
            )
            for e in entries
        ]
        frozen = backoff(rows, *bundle)
        continual = backoff(rows, *bundle, adaptive=True)
        for event, (primary, score, used), (_, adaptive, _) in zip(
            entries, frozen, continual, strict=True
        ):
            kind = "cohort" if used else ("returning", "known origin", "no context")[primary[2]]
            record = {"context": kind, "frozen": None, "adaptive": None}
            if score[2] != 2:
                record.update(frozen=score[0], adaptive=adaptive[0], flag=score[1])
                report["scored"] += 1
                report["cohort"] += int(used)
            else:
                report["abstained"] += 1
            staged.append((event, record))
    for e, record in staged:
        by_tx[e["transaction"]]["graph"]["inductive"][e["id"]] = record
    report["state"] = "shadow"
    return report
