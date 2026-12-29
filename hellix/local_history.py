"""Exploratory online baselines. Thresholds and transition estimates lag by one hour."""

from collections import Counter
from math import log

from .behavior import VOCAB

MIN_HISTORY = 1000


def percentile(histogram):
    n = sum(histogram.values())
    if n < MIN_HISTORY:
        return None
    remaining = (n * 99 + 99) // 100
    for score, count in sorted(histogram.items()):
        remaining -= count
        if remaining <= 0:
            return score


class LocalHistory:
    def __init__(self):
        self.hour = None
        self.frozen = Counter()
        self.totals = Counter()
        self.progress = Counter()
        self.hist = {"transition": Counter(), "sharing": Counter(), "edge": Counter()}
        self.limits = {k: None for k in self.hist}
        self.degree = Counter()
        self.actor_counts = Counter()
        self.device_counts = Counter()
        self.edge_counts = Counter()
        self.actor_degree = Counter()

    def advance(self, t, batch, timeline):
        hour = t // 3600
        if self.hour != hour:
            for (prior, current), n in self.progress.items():
                self.frozen[prior, current] += n
                self.totals[prior] += n
            self.progress.clear()
            self.limits = {k: percentile(v) for k, v in self.hist.items()}
            self.hour = hour
        # Distinct prior actors per origin. Repeated activity on an existing edge adds no novelty.
        sharing = {}
        updates = []
        strengths = {}
        for actor, devices in batch.items():
            peak = 0
            strength = 0.0
            for device in devices:
                # Reciprocal familiarity. Discount high-degree accounts and shared origins.
                visits = self.edge_counts[actor, device]
                strength = max(
                    strength,
                    (1 + self.actor_counts[actor])
                    * (1 + self.device_counts[device])
                    / (
                        (1 + self.actor_degree[actor])
                        * (1 + self.degree[device])
                        * (1 + visits) ** 2
                    ),
                )
                if (actor, device) not in timeline.origins:
                    peak = max(peak, self.degree[device])
                    updates.append(device)
            sharing[actor] = peak
            strengths[actor] = round(log(1 + strength), 2)
        for actor, devices in batch.items():
            for device in devices:
                if (actor, device) not in timeline.origins:
                    self.actor_degree[actor] += 1
                self.actor_counts[actor] += 1
                self.device_counts[device] += 1
                self.edge_counts[actor, device] += 1
        self.degree.update(updates)
        scored = []
        for actor, row in timeline.advance(t, batch):
            pair = row[-2], row[-1]
            # Quantize to 0.01 nat so past-score histograms stay bounded.
            surprise = round(log((self.totals[pair[0]] + VOCAB) / (self.frozen[pair] + 1)), 2)
            self.progress[pair] += 1
            scores = {"transition": surprise, "sharing": sharing[actor], "edge": strengths[actor]}
            for key, value in scores.items():
                self.hist[key][value] += 1
            scored.append((actor, row, scores, self.limits))
        return scored
