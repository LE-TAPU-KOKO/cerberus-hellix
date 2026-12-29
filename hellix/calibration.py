"""Separate, predeclared risk screens for the two directions of a reserve panel."""

from functools import lru_cache
from math import exp, fsum, lgamma, log, log1p

LEVELS = (50, 70, 85, 95)
LIMITS = {"supported": 0.05, "review": 0.15}
ALPHA = 0.05 / (len(LEVELS) * len(LIMITS))


@lru_cache(maxsize=1024)
def upper(n, errors):
    """One-sided Clopper-Pearson limit after allowing one additional error."""
    if not 0 <= errors <= n <= 4096:
        raise ValueError("Invalid calibration counts")
    k = min(n, errors + 1)
    if k == n:
        return 1.0
    coeff = [lgamma(n + 1) - lgamma(i + 1) - lgamma(n - i + 1) for i in range(k + 1)]
    lo, hi = 0.0, 1.0
    for _ in range(44):
        p = (lo + hi) / 2
        a, b = log(p), log1p(-p)
        cdf = fsum(exp(c + i * a + (n - i) * b) for i, c in enumerate(coeff))
        if cdf > ALPHA:
            lo = p
        else:
            hi = p
    return hi


def calibrate(records):
    """Triples of agreed direction (None if split), weaker score, and audited truth."""
    data = list(records)
    if len(data) > 4096:
        raise ValueError("Too many calibration cases")
    result = {}
    for decision, limit in LIMITS.items():
        conflict = decision == "review"
        selected = None
        trials = []
        for threshold in LEVELS:
            labels = [y for answer, score, y in data if answer is conflict and score >= threshold]
            wrong = sum(y != conflict for y in labels)
            bound = upper(len(labels), wrong)
            row = {
                "threshold": threshold,
                "n": len(labels),
                "errors": wrong,
                "upper": round(bound, 7),
            }
            trials.append(row)
            if selected is None and bound <= limit:
                selected = row
        result[decision] = {"limit": limit, "chosen": selected, "trials": trials}
    return {"cases": len(data), "rules": result}


def decide(profile, conflict, score):
    if conflict is None:
        return "undecided", "reserve reports disagree"
    decision = "review" if conflict else "supported"
    chosen = profile["rules"][decision]["chosen"]
    if chosen is None:
        return "undecided", "no qualifying domain threshold"
    if score < chosen["threshold"]:
        return "undecided", "below domain threshold"
    return decision, "matching reserve evidence"


class Monitor:
    """Track post-calibration errors separately. Never reopen a stopped direction."""

    def __init__(self, profile):
        self.profile = profile
        self.tracks = {d: [0.0] * 3 for d in LIMITS}
        self.state = {d: {"audited": 0, "errors": 0, "stopped": False, "peak": 1.0} for d in LIMITS}

    def update(self, answer, score, truth):
        direction, _ = decide(self.profile, answer, score)
        if direction == "undecided":
            return
        track = self.state[direction]
        if track["stopped"]:
            return
        track["audited"] += 1
        wrong = answer != truth
        track["errors"] += int(wrong)
        p = LIMITS[direction]
        n = track["audited"]
        # Mix over all possible change points j, with weights 1/(j*(j+1)).
        for i, s in enumerate((0.1, 0.4, 0.8)):
            q = p + s * (1 - p)
            ratio = q / p if wrong else (1 - q) / (1 - p)
            self.tracks[direction][i] = (self.tracks[direction][i] + 1 / (n * (n + 1))) * ratio
        value = sum(self.tracks[direction]) / 3 + 1 / (n + 1)
        track["peak"] = max(track["peak"], round(value, 5))
        track["stopped"] = value >= 40

    def assess(self, answer, score):
        direction, reason = decide(self.profile, answer, score)
        if direction != "undecided" and self.state[direction]["stopped"]:
            return "undecided", "reserve error alarm"
        return direction, reason

    def review_enabled(self):
        return (
            bool(self.profile["rules"]["review"]["chosen"]) and not self.state["review"]["stopped"]
        )

    def enabled(self):
        return any(
            row["chosen"] and not self.state[k]["stopped"]
            for k, row in self.profile["rules"].items()
        )
