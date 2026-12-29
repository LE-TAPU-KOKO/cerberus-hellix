"""Same locked frame, many independent audit draws. Labels are available only to the evaluator."""

from hashlib import sha256
from statistics import mean

from hellix import calibration
from hellix.limited import BUDGETS, Frame, sample

DRAWS = 100


def keyed(name, i):
    return int(sha256(f"0.19/{name}/{i}".encode()).hexdigest(), 16) / 2**256


def metrics(reviews, bad):
    return {"reviews": reviews, "wrong": bad, "correct": reviews - bad}


def trial(pairs, truth, tag, draws=DRAWS):
    frame = Frame.freeze(pairs)
    gold = {i for i in frame.candidates if not truth[i]}
    results = {}
    population = len(pairs)
    values = [(x > 0 if (x > 0) == (y > 0) else None, min(abs(x), abs(y))) for x, y in pairs]
    for budget in BUDGETS:
        history = []
        for j in range(draws):
            seed = f"{tag}/{j}"
            chosen = frame.draw(budget, seed)
            labels = {i: truth[i] for i in chosen.targeted + chosen.background}
            report = frame.assess(budget, seed, labels)
            bad = len(gold.difference(labels))
            passed = report["release"]
            size = report["remaining"]
            old = sample(range(population), budget, seed + "/old")
            prev = calibration.calibrate((*values[i], truth[i]) for i in old)
            threshold = prev["rules"]["review"]["chosen"]
            old_issued = old_wrong = 0
            if threshold:
                hold = set(old)
                for i, (agree, level) in enumerate(values):
                    if i not in hold and agree and level >= threshold["threshold"]:
                        old_issued += 1
                        old_wrong += int(not truth[i])
            history.append(
                {
                    "issued": int(passed),
                    "pre_direction": int(report["pre_direction"]),
                    "pre_direction_reviews": size if report["pre_direction"] else 0,
                    "pre_direction_wrong": bad if report["pre_direction"] else 0,
                    "bound_passes": int(report["passes_bound"]),
                    "flagged": int(bool(report["flags"])),
                    "linked": int(any(x["flag"] for x in report["conditional"])),
                    "joint": int(report["errors"] >= 2),
                    "unsafe": int(passed and bad * 100 > 15 * size),
                    "bound_failures": int(bad > report["upper_count"]),
                    "labels": len(labels),
                    "review": size if passed else 0,
                    "wrong": bad if passed else 0,
                    "deferred": population - len(labels) - (size if passed else 0),
                    "raw_reviews": size,
                    "raw_wrong": bad,
                    "bound_reviews": size if report["passes_bound"] else 0,
                    "bound_wrong": bad if report["passes_bound"] else 0,
                    "prior_reviews": old_issued,
                    "prior_wrong": old_wrong,
                }
            )
        results[str(budget)] = {key: round(mean(h[key] for h in history), 4) for key in history[0]}
    return {
        "size": population,
        "positive": sum(truth),
        "similarity": frame.similarity,
        "agreement": metrics(len(frame.candidates), len(gold)),
        "budgets": results,
    }
