"""One fixed, review-only audit of a finite population. No model independence assumption."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from math import comb

BUDGETS = (0, 8, 16, 32, 48, 64)
MIN_SCORE = 70


def tail(total, bad, n, k):
    """Numerator for P(X <= k) given n draws without replacement."""
    return sum(
        comb(bad, i) * comb(total - bad, n - i)
        for i in range(max(0, n + bad - total), min(k, n, bad) + 1)
    )


@lru_cache(maxsize=8192)
def upper_count(total, n, errors):
    """Largest remaining count compatible with the 5% test, allowing one missed error."""
    if not 0 <= errors <= n <= min(total, 64) or total > 4096:
        raise ValueError("Invalid finite population")
    k = min(errors + 1, n)
    denominator = comb(total, n)
    lo, hi = 0, total - n
    while lo < hi:
        m = (lo + hi + 1) // 2
        if 20 * tail(total, k + m, n, k) > denominator:
            lo = m
        else:
            hi = m - 1
    return lo


def resemblance(pairs):
    """Concentration-adjusted identical signed scores. A warning, not an ownership test."""
    n = len(pairs)
    a = Counter(x for x, _ in pairs)
    b = Counter(y for _, y in pairs)
    same = sum(x == y for x, y in pairs)
    chance = sum(a[x] * b[x] for x in a)
    matches = sum((x > 0) == (y > 0) for x, y in pairs)
    positive = sum(x > 0 for x, _ in pairs)
    scale = n * n - chance
    excess = (same * n - chance) / scale if scale else None
    return {
        "identical": same,
        "same_direction": matches,
        "direction_flag": n >= 32 and matches == n and min(positive, n - positive) >= 8,
        "distinct": [len(a), len(b)],
        "excess": None if excess is None else round(excess, 6),
        "indistinguishable": bool(n == same and min(len(a), len(b)) < 3),
        "flag": bool(
            n >= 32 and min(len(a), len(b)) >= 3 and excess is not None and excess >= 0.85
        ),
    }


def dependence(pairs, labels):
    """One-sided Fisher tests, within truth class, on background draws only."""
    rows = []
    for truth in (False, True):
        group = [pairs[i] for i, y in labels.items() if y is truth]
        n = len(group)
        left = sum((x > 0) != truth for x, _ in group)
        right = sum((y > 0) != truth for _, y in group)
        both = sum((x > 0) != truth and (y > 0) != truth for x, y in group)
        den = comb(n, right)
        num = den - tail(n, left, right, both - 1)
        rows.append(
            {
                "truth": truth,
                "n": n,
                "errors": [left, right],
                "both": both,
                "p": round(num / den, 7),
                "flag": both >= 2 and 40 * num <= den,
            }
        )
    return rows


@dataclass(frozen=True)
class Draw:
    background: tuple
    targeted: tuple
    candidates: tuple


def sample(indices, n, seed):
    """Partial Fisher-Yates. Use a fresh unpredictable seed after locking the frame."""
    pool = list(indices)
    selected = []
    for j in range(min(n, len(pool))):
        size = len(pool)
        ceiling = 2**256 - (2**256 % size)
        counter = 0
        while True:
            r = int.from_bytes(sha256(f"{seed}/{j}/{counter}".encode()).digest(), "big")
            if r < ceiling:
                break
            counter += 1
        pos = r % size
        selected.append(pool[pos])
        pool[pos] = pool[-1]
        pool.pop()
    return tuple(selected)


@dataclass(frozen=True)
class Frame:
    pairs: tuple
    candidates: tuple
    similarity: dict

    @classmethod
    def freeze(cls, pairs, matching=None):
        data = tuple(pairs)
        if not 1 <= len(data) <= 4096 or any(
            type(v) is not int or not 50 <= abs(v) <= 100 for pair in data for v in pair
        ):
            raise ValueError("Invalid report scores")
        masks = matching if matching is not None else [True] * len(data)
        candidates = tuple(
            i
            for i, ((a, b), ok) in enumerate(zip(data, masks, strict=True))
            if ok and min(a, b) >= MIN_SCORE
        )
        return cls(data, candidates, resemblance(data))

    def draw(self, budget, seed):
        if type(budget) is not int or budget not in BUDGETS:
            raise ValueError("Choose a fixed audit budget")
        bg = sample(range(len(self.pairs)), 16 if budget >= 48 else 0, seed + "/background")
        removed = set(bg)
        candidates = tuple(i for i in self.candidates if i not in removed)
        targeted = sample(candidates, budget - len(bg), seed + "/review")
        return Draw(bg, targeted, candidates)

    def assess(self, budget, seed, labels):
        draw = self.draw(budget, seed)
        if set(labels) != set(draw.background + draw.targeted) or any(
            type(i) is not int or type(v) is not bool for i, v in labels.items()
        ):
            raise ValueError("Expected only the preselected adjudications")
        diagnostics = dependence(self.pairs, {i: labels[i] for i in draw.background})
        k = sum(not labels[i] for i in draw.targeted)
        n = len(draw.targeted)
        total = len(draw.candidates)
        remaining = total - n
        upper = upper_count(total, n, k)
        flags = []
        if self.similarity["flag"]:
            flags.append("near-identical scores")
        if any(x["flag"] for x in diagnostics):
            flags.append("linked errors in background audit")
        if k >= 2:
            flags.append("repeated joint review errors")
        eligible = bool(remaining and 100 * upper <= 15 * remaining)
        initial = eligible and not flags
        if self.similarity["indistinguishable"]:
            flags.append("no observable source diversity")
        before_direction = eligible and not flags
        if self.similarity["direction_flag"]:
            flags.append("identical directions across mixed cases")
        return {
            "pre_direction": before_direction,
            "initial_release": initial,
            "size": len(self.pairs),
            "budget": budget,
            "audited": len(labels),
            "background": len(draw.background),
            "targeted": n,
            "candidates": len(self.candidates),
            "errors": k,
            "remaining": remaining,
            "upper_count": upper,
            "upper": round(upper / remaining, 7) if remaining else None,
            "limit": 0.15,
            "similarity": self.similarity,
            "conditional": diagnostics,
            "flags": flags,
            "passes_bound": eligible,
            "release": eligible and not flags,
        }
