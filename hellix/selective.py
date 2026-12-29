"""Evidence allocation and shadow scoring. No provider, network or intervention calls."""

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Channel:
    name: str
    sensitivity: float
    false_alarm: float
    availability: float = 1.0

    def __post_init__(self):
        if not (0 < self.false_alarm < self.sensitivity < 1 and 0 <= self.availability <= 1):
            raise ValueError("Invalid assumed verifier rates")

    def update(self, p, reply):
        if reply == "unavailable":
            return p
        hit, fp = self.sensitivity, self.false_alarm
        if reply == "consistent":
            hit, fp = 1 - hit, 1 - fp
        elif reply != "conflict":
            raise ValueError("Unknown verification result")
        return p * hit / (p * hit + (1 - p) * fp)

    def value(self, p):
        # Prior Bayes error less error after a binary signal, marginalized over responses.
        hit, fp = self.sensitivity, self.false_alarm
        residual = min(p * hit, (1 - p) * fp) + min(p * (1 - hit), (1 - p) * (1 - fp))
        return self.availability * max(0, min(p, 1 - p) - residual)


def entropy(p):
    return -sum(x * math.log2(x) for x in (p, 1 - p) if x > 0)


def choose(p, channels):
    if not 0 <= p <= 1:
        raise ValueError("Invalid risk")
    return max(channels, key=lambda c: c.value(p))


def allocate(prior, gain, site, budget, method, seed=707):
    """Retrospective queue. No hidden fields, outcomes, IDs or labels used as features."""
    p = np.asarray(prior, dtype=float)
    v = np.asarray(gain, dtype=float)
    s = np.asarray(site)
    if (
        not 0 <= budget <= 1
        or p.ndim != 1
        or p.shape != s.shape
        or p.shape != v.shape
        or not np.isfinite(v).all()
        or not ((p >= 0) & (p <= 1)).all()
    ):
        raise ValueError("Invalid allocation input")
    priority = {"random": np.zeros_like(p), "entropy": -np.abs(p - 0.5), "risk": p, "value": v}[
        method
    ]
    rank = np.lexsort((np.random.default_rng(seed).random(len(p)), -priority, s))
    _, start, counts = np.unique(s[rank], return_index=True, return_counts=True)
    pick = np.zeros(len(p), dtype=bool)
    for i, n in zip(start, counts, strict=True):
        pick[rank[i : i + int(n * budget)]] = True
    return pick
