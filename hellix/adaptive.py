"""Audit-only trust estimates and finite-horizon evidence decisions.

Loss units are illustrative. The deletion envelope is a sensitivity check, not
a calibrated probability interval. All callers retain the original evidence gates.
"""

from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache
from math import prod


@dataclass(frozen=True)
class Costs:
    delay: float = 2
    reads: tuple[float, float, float] = (0.03, 0.05, 0.08)
    miss: float = 40
    alarm: float = 8


COSTS = {"balanced": Costs(), "expensive": Costs(reads=(0.9, 1.0, 1.2)), "urgent": Costs(delay=5)}
UNKNOWN = -1
FAILED = 2


@dataclass(frozen=True)
class Source:
    sensitivity: float
    specificity: float
    positive: int
    negative: int
    suspended: bool


class History:
    def __init__(self):
        self.panels = defaultdict(lambda: deque(maxlen=256))
        self.outcomes = defaultdict(lambda: (deque(maxlen=32), deque(maxlen=32)))

    def update(self, keys, reports, truth):
        if type(truth) is not bool or len(set(keys)) != len(keys):
            raise ValueError("Invalid audit")
        if len(keys) != len(reports) or any(type(v) is not bool for v in reports):
            raise ValueError("Expected binary reports")
        self.panels[tuple(keys)].append((sum(int(v) << i for i, v in enumerate(reports)), truth))
        for key, vote in zip(keys, reports, strict=True):
            self.outcomes[key][truth].append(vote == truth)

    def source(self, key):
        neg, pos = self.outcomes[key]

        def mean(group):
            return (sum(group) + 3) / (len(group) + 4)

        def failed(group):
            return len(group) >= 3 and sum(list(group)[-3:]) <= 1

        return Source(mean(pos), mean(neg), len(pos), len(neg), failed(pos) or failed(neg))


def posterior(sources, seen):
    ratios = []
    for src, value in zip(sources, seen, strict=True):
        if src.suspended or value not in (0, 1):
            continue
        r = (
            src.sensitivity / (1 - src.specificity)
            if value
            else (1 - src.sensitivity) / src.specificity
        )
        ratios.append(min(12.0, max(1 / 12, r)))
    odds = prod(ratios)
    variants = [odds] + [odds / x for x in ratios]

    def prob(x):
        return x / (1 + x)

    return prob(odds), prob(min(variants)), prob(max(variants))


@dataclass(frozen=True)
class Choice:
    decision: str
    risk: float
    next_read: int | None
    reason: str


@lru_cache(maxsize=8192)
def plan(sources, seen, budget, allow_clear, costs, threshold=2):
    """Minimize modeled read plus terminal loss, allowing deferral at each node."""
    if (
        type(budget) is not int
        or not 0 <= budget <= 3
        or len(sources) != 3
        or len(seen) != 3
        or threshold not in (2, 3)
    ):
        raise ValueError("Invalid decision inputs")
    active = tuple(i for i, s in enumerate(sources) if not s.suspended)
    known = {seen[i] for i in active if seen[i] != UNKNOWN}
    todo = [i for i in active if seen[i] == UNKNOWN]
    stop = Choice("undecided", costs.delay, None, "defer at lower modeled cost")
    if len(active) < threshold:
        return Choice("undecided", costs.delay, None, "too few eligible sources")
    if FAILED in known or len(known) > 1:
        return Choice("undecided", costs.delay, None, "unavailable or conflicting reports")
    p, lo, hi = posterior(sources, seen)
    if not todo:
        if known == {1} and (1 - lo) * costs.alarm < stop.risk:
            return Choice(
                "review", (1 - lo) * costs.alarm, None, "corroborated conflict within cost limit"
            )
        if known == {0} and allow_clear and len(active) == 3 and hi * costs.miss < stop.risk:
            return Choice("supported", hi * costs.miss, None, "clear evidence within cost limit")
        if known == {0} and (not allow_clear or len(active) < 3):
            return Choice(
                "undecided", costs.delay, None, "earlier evidence or clear quorum incomplete"
            )
        return stop
    if len(todo) > budget:
        return Choice("undecided", costs.delay, None, "budget cannot resolve all eligible reports")
    for i in todo:
        src = sources[i]
        chance = p * src.sensitivity + (1 - p) * (1 - src.specificity)
        loss = costs.reads[i]
        for vote, weight in ((1, chance), (0, 1 - chance)):
            nxt = seen[:i] + (vote,) + seen[i + 1 :]
            loss += weight * plan(sources, nxt, budget - 1, allow_clear, costs, threshold).risk
        if loss < stop.risk - 1e-10:
            stop = Choice("undecided", loss, i, "acquire evidence")
    return stop


def run(sources, read, profile="balanced", budget=3, allow_clear=True, threshold=2, groups=None):
    """Read only chosen sources. The callback returns 0, 1 or FAILED."""
    costs = COSTS[profile]
    seen = (UNKNOWN,) * 3
    path = []
    while True:
        choice = (
            plan(sources, seen, budget - len(path), allow_clear, costs, threshold)
            if groups is None
            else joint_plan(groups, seen, budget - len(path), allow_clear, costs, threshold)
        )
        i = choice.next_read
        if i is None:
            break
        value = read(i)
        if value not in (0, 1, FAILED):
            raise ValueError("Unexpected evidence value")
        seen = seen[:i] + (value,) + seen[i + 1 :]
        path.append({"slot": i, "projected": round(choice.risk, 5), "cost": costs.reads[i]})
    _, low, high = posterior(sources, seen)
    selected = (
        groups[sum(v << i for i, v in enumerate(seen))]
        if groups and all(v in (0, 1) for v in seen)
        else None
    )
    return {
        "mode": "joint" if groups else "marginal",
        "pattern": selected,
        "decision": choice.decision,
        "reason": choice.reason,
        "range": [round(low, 5), round(high, 5)],
        "read_cost": round(sum(x["cost"] for x in path), 5),
        "terminal_loss": round(choice.risk, 5),
        "policy": profile,
        "path": path,
    }


def patterns(history, keys):
    groups = [[] for _ in range(8)]
    for mask, y in history.panels.get(tuple(keys), ()):
        groups[mask].append(y)
    if max(map(len, groups)) < 12:
        return None
    return tuple((len(g), sum(g), sum(g[-2:])) for g in groups)


@lru_cache(maxsize=8192)
def joint_plan(groups, seen, budget, allow_clear, costs, threshold):
    if not 0 <= budget <= 3 or threshold not in (2, 3):
        raise ValueError("Invalid budget or threshold")
    masks = [
        m for m in range(8) if all(v == UNKNOWN or ((m >> i) & 1) == v for i, v in enumerate(seen))
    ]
    best = Choice("undecided", costs.delay, None, "no affordable audited pattern")
    if not masks:
        return Choice("undecided", costs.delay, None, "unavailable observation")
    todo = [i for i, v in enumerate(seen) if v == UNKNOWN]
    if not todo:
        n, yes, recent = groups[masks[0]]
        if n >= 12:
            loss = (n - yes + 1) / (n + 1) * costs.alarm
            if sum(seen) >= threshold and recent == 2 and loss < costs.delay:
                return Choice("review", loss, None, "audited conflict pattern")
            loss = (yes + 1) / (n + 1) * costs.miss
            if allow_clear and sum(seen) == 0 and recent == 0 and loss < costs.delay:
                return Choice("supported", loss, None, "audited clear pattern")
        return best
    if len(todo) > budget:
        return Choice("undecided", costs.delay, None, "budget cannot resolve pattern")
    for i in todo:
        loss = costs.reads[i]
        for value in (0, 1):
            child = seen[:i] + (value,) + seen[i + 1 :]
            weight = sum(1 + groups[m][0] for m in masks if (m >> i) & 1 == value) / sum(
                1 + groups[m][0] for m in masks
            )
            loss += (
                weight * joint_plan(groups, child, budget - 1, allow_clear, costs, threshold).risk
            )
        if loss < best.risk - 1e-10:
            best = Choice("undecided", loss, i, "acquire evidence")
    return best
