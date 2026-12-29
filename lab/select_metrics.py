"""Shared retrospective evaluation. Abstention stays in the recall denominator."""

import numpy as np

from lab.context_eval import metrics

POLICIES = {
    "none": ("value", 0, 1),
    "random": ("random", 0.20, 1),
    "entropy": ("entropy", 0.20, 1),
    "risk": ("risk", 0.20, 1),
    "value": ("value", 0.20, 1),
    "small": ("value", 0.05, 1),
    "full": ("value", 1, 1),
    "outage": ("value", 0.20, 0.5),
    "missing": ("value", 0.20, 0),
}


def summary(y, p, flags, asked, replied):
    result = metrics(y, p, flags)
    ece = 0
    for i in range(10):
        idx = np.minimum((p * 10).astype(int), 9) == i
        if idx.any():
            ece += abs(float(np.sum(y[idx] - p[idx]))) / len(p)
    result.update(
        asked=int(asked.sum()),
        answered=int(replied.sum()),
        selected_marks=int(y[asked].sum()),
        background_asked=int((y[asked] == 0).sum()),
        brier=float(np.mean((p - y) ** 2)),
        ece=ece,
    )
    return result


def conformal(cal_y, cal_p, y, p):
    members = []
    coverage = []
    for label in (0, 1):
        scores = np.sort(abs(cal_p[cal_y == label] - label))
        if not len(scores):
            raise ValueError("Missing class in calibration")
        count = len(scores) - np.searchsorted(scores, abs(p - label), side="left")
        include = (count + 1) / (len(scores) + 1) > 0.1
        members.append(include)
        coverage.append(float(include[y == label].mean()) if (y == label).any() else None)
    zero, one = members
    decisive = zero ^ one
    return {
        "coverage": float(np.mean(np.where(y == 1, one, zero))),
        "class_coverage": coverage,
        "singleton": int(decisive.sum()),
        "empty": int((~zero & ~one).sum()),
        "double": int((zero & one).sum()),
        "singleton_error": float(np.mean(one[decisive] != y[decisive])) if decisive.any() else None,
    }
