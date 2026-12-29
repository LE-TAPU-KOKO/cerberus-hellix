"""Small-label flow screening. Fit transforms on the query pool only."""

import json
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from scipy.stats import rankdata

from .flow_audit import predict
from .limited import Frame, sample
from .trust import ROOT

ENCODER = "bench/rare-encoder.json"
MODEL_HASH = "e6305ce41d9b39cf5d8dd66885533c7b2ddc4995998506f20f55e1f5bf520371"
MODES = ("prior", "random", "raw", "fixed", "active")


def measures(X):
    t, a, b, p = X.T
    count = np.maximum(1, p)
    return np.log1p(np.column_stack([t, a, b, p, (a + b) / count, t / count, a / count, b / count]))


def align(X, reference, mean, std, adapt):
    """Blend absolute scale with smoothed local percentile coordinates."""
    x = measures(X)
    base = np.clip((x - mean) / std, -5, 5)
    if not adapt:
        return base
    ref = np.sort(measures(reference), axis=0)
    ranks = np.column_stack(
        [
            (r.searchsorted(v, "left") + r.searchsorted(v, "right") + 1) / (2 * (len(r) + 1))
            for v, r in zip(x.T, ref.T, strict=True)
        ]
    )
    return 0.4 * base + 0.6 * (ranks - 0.5) * np.sqrt(12)


@lru_cache(maxsize=1)
def encoder():
    data = (ROOT / ENCODER).read_bytes()
    if sha256(data).hexdigest() != MODEL_HASH:
        raise ValueError("Unexpected encoder artifact")
    obj = json.loads(data)
    if obj["version"] != 1:
        raise ValueError("Unsupported encoder")
    params = [np.array(p) for p in obj["weights"]]
    if [x.shape for x in params] != [(32, 4), (32,), (8, 32), (8,)] or not all(
        np.isfinite(p).all() for p in params
    ):
        raise ValueError("Invalid encoder")
    mean, std = np.array(obj["mean"]), np.array(obj["std"])
    if (
        mean.shape != (8,)
        or std.shape != (8,)
        or not np.isfinite([mean, std]).all()
        or (std <= 0).any()
    ):
        raise ValueError("Invalid normalization")
    return MODEL_HASH, mean, std, params


def embed(x, weights):
    a, b, c, d = weights
    return np.tanh(np.tanh(x @ a.T + b) @ c.T + d)


def percentile(x):
    return (rankdata(x) - 0.5) / len(x)


def split(size, seed):
    pool = np.array(sample(range(size), size // 2, seed + "/pool"))
    return pool, np.delete(np.arange(size), pool)


def neighbors(dist, labels):
    """A local score, not an estimated attack probability."""
    k = min(5, len(labels))
    indices = np.argsort(dist, axis=1, kind="stable")[:, :k]
    mass = 1 / np.maximum(np.take_along_axis(dist, indices, axis=1), 1e-6) ** 2
    return np.sum(mass * labels[indices], axis=1) / mass.sum(axis=1)


def score_code(v):
    return (1 if v >= 0.5 else -1) * int(100 * max(v, 1 - v))


@dataclass(frozen=True)
class Scores:
    rank: np.ndarray
    pairs: tuple

    @property
    def frame(self):
        return Frame.freeze(self.pairs)


@dataclass(frozen=True)
class Screen:
    mode: str
    pool: np.ndarray
    test: np.ndarray
    features: tuple
    density: np.ndarray
    rarity: np.ndarray

    @classmethod
    def build(cls, X, pool, test, mode="active"):
        if (
            mode not in MODES
            or len(pool) < 32
            or len(test) < 1
            or len(X) > 4096
            or X.shape != (len(X), 4)
        ):
            raise ValueError("Invalid screening cohort")
        if (
            sorted([*pool, *test]) != list(range(len(X)))
            or not np.isfinite(X).all()
            or np.any(X < 0)
        ):
            raise ValueError("Invalid flow split")
        if mode == "prior":
            # Only the reference half supplies the old transform statistics.
            t, a, b, p = X.T
            old = (X, np.column_stack((t, a + b, (a + b) / np.maximum(p, 1), p)))
            features = tuple(
                (z - z[pool].mean(axis=0)) / np.maximum(z[pool].std(axis=0), 1e-8)
                for z in map(np.log1p, old)
            )
            return cls(mode, pool, test, features, np.zeros(len(pool)), np.zeros(len(X)))
        _, mean, std, weights = encoder()
        direct = align(X, X[pool], mean, std, mode != "fixed")
        raw = direct[:, :4]
        shape = direct[:, [0, 3, 4, 5, 6, 7]]
        first = raw if mode == "raw" else np.column_stack((raw, embed(raw, weights)))
        features = (first, shape)
        radius = []
        for space in features:
            tree = cKDTree(space[pool])
            r = tree.query(space, k=9)[0][:, -1]
            # Keep the query and evaluation normalization entirely anchored to the pool.
            ref = np.sort(r[pool])
            radius.append(
                (ref.searchsorted(r, "left") + ref.searchsorted(r, "right")) / (2 * len(pool))
            )
        anomaly = np.mean(radius, axis=0)
        return cls(mode, pool, test, features, anomaly[pool], anomaly)

    def distances(self, which, known):
        return tuple(
            cdist(space[which], space[known], metric=metric)
            for space, metric in zip(self.features, ("euclidean", "cityblock"), strict=True)
        )

    def query(self, seed, answers):
        """One four-item round. Expects only outcomes of earlier queries."""
        n = len(answers)
        if n not in range(0, 32, 4) or not set(answers) <= set(self.pool):
            raise ValueError("Invalid query history")
        if self.mode in ("prior", "random") or not n:
            return tuple(int(i) for i in sample(self.pool, 32, seed + "/order")[n : n + 4])
        labels = np.array(list(answers.values()), dtype=float)
        distances = self.distances(self.pool, list(answers))
        a, b = (neighbors(d, labels) for d in distances)
        risk = (a + b) * 0.5
        uncertainty = 1 - np.abs(2 * risk - 1)
        novelty = self.density
        diverse = np.mean([percentile(d.min(axis=1)) for d in distances], axis=0)
        # Relevance, unresolved boundary, isolated regions and unexplored coverage.
        utility = (
            risk + 0.1 * novelty,
            0.55 * uncertainty + 0.3 * np.abs(a - b) + 0.15 * risk,
            novelty,
            diverse * (1 - 0.4 * novelty),
        )
        rng = np.random.default_rng(int(sha256(f"{seed}/{n}".encode()).hexdigest()[:16], 16))
        excluded = np.isin(self.pool, list(answers))
        result = []
        for task in utility:
            value = task + 0.3 * diverse + rng.uniform(0, 0.025, len(self.pool))
            j = int(np.argmax(np.where(excluded, -np.inf, value)))
            result.append(int(self.pool[j]))
            excluded[j] = True
            # Avoid spending a whole round in the same local neighborhood.
            nearby = self.distances(self.pool, [self.pool[j]])
            diverse = np.minimum(diverse, np.mean([percentile(d[:, 0]) for d in nearby], axis=0))
        return tuple(result)

    def score(self, answers):
        if not set(answers) <= set(self.pool) or len(answers) not in (8, 16, 32):
            raise ValueError("Expected a completed labeling budget")
        known = list(answers)
        labels = np.array(list(answers.values()), dtype=float)
        if self.mode == "prior":
            pairs = tuple(predict(self.features, known, self.test, labels))
            arr = np.array(pairs)
            return Scores(np.where(arr > 0, arr / 100, 1 + arr / 100).mean(axis=1), pairs)
        distances = self.distances(self.test, known)
        a, b = (neighbors(d, labels) for d in distances)
        relevance = 0.5 * (a + b)
        rank = 0.9 * relevance + 0.1 * self.rarity[self.test]
        pairs = tuple((score_code(x), score_code(y)) for x, y in zip(a, b, strict=True))
        return Scores(rank, pairs)
