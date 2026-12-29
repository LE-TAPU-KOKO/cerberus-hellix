"""Real incident triage. Only a training organization can update a probability table."""

import json
import shutil
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import numpy as np

from hellix.selective import allocate
from lab.select_data import BASE, ROOT, checked
from lab.select_metrics import POLICIES, conformal, summary


def incidents():
    with (
        tempfile.TemporaryDirectory(dir=BASE) as tmp,
        duckdb.connect(config={"threads": 4, "memory_limit": "2GB"}) as db,
    ):
        target = Path(tmp) / "test.csv"
        with zipfile.ZipFile(checked("guide.zip")) as archive:
            entry = archive.getinfo("GUIDE_Test.csv")
            if entry.file_size != 1087963831:
                raise ValueError("Unexpected size")
            with archive.open(entry) as f, target.open("wb") as out:
                shutil.copyfileobj(f, out, 1024**2)
        db.execute("SET temp_directory = ?", [tmp])
        db.execute(
            """CREATE TEMP TABLE evidence AS SELECT OrgId::BIGINT org,IncidentId::BIGINT incident,
        AlertId::BIGINT alert,Timestamp::TIMESTAMP stamp,Category cat,DetectorId det,IncidentGrade grade,
        CASE EntityType WHEN 'User' THEN 1 WHEN 'Ip' THEN 2 WHEN 'Machine' THEN 4 ELSE 8 END bit_value
        FROM read_csv(?,header=true,all_varchar=true)""",
            [str(target)],
        )
        raw = db.sql("SELECT COUNT(*) FROM evidence").fetchone()[0]
        data = db.sql("""WITH labels AS (
        SELECT org,incident, MIN(grade) grade FROM evidence GROUP BY org,incident
        HAVING COUNT(DISTINCT grade)=1 AND COUNT(grade)=COUNT(*)
        AND MIN(grade) IN ('TruePositive','FalsePositive','BenignPositive')),
        alerts AS (SELECT org,incident,alert,MIN(stamp) stamp,MIN(cat) cat, MIN(det) det,
        BIT_OR(bit_value) mix FROM evidence GROUP BY org,incident,alert),
        first_alert AS (SELECT * FROM alerts QUALIFY row_number() OVER
        (PARTITION BY org,incident ORDER BY stamp,alert)=1)
        SELECT org,cat,det,mix,CAST(grade='TruePositive' AS INTEGER) y FROM first_alert
        JOIN labels USING(org,incident) ORDER BY org,stamp,incident""").fetchall()
        return raw, data


def split(rows):
    groups = [[], [], []]
    for r in rows:
        org = r[0] % 10
        groups[0 if org < 6 else 1 if org < 8 else 2].append(r)
    return groups


class Estimator:
    def __init__(self, train):
        count = Counter()
        total = Counter()
        outcomes = defaultdict(Counter)
        self.fallback = (sum(r[-1] for r in train) + 1) / (len(train) + 2)
        self.tables = {}
        for _, cat, det, mix, y in train:
            count[cat] += 1
            total[cat] += y
            for k, v in enumerate((det, mix)):
                outcomes[cat, k][v, y] += 1
        for cat, n in count.items():
            p = (total[cat] + 10 * self.fallback) / (n + 10)
            best = None
            for k in (0, 1):
                cells = outcomes[cat, k]
                probs = {}
                residual = 0.0
                for v in sorted({v for v, _ in cells}, key=str):
                    support = cells[v, 0] + cells[v, 1]
                    prob = (cells[v, 1] + 20 * p) / (support + 20)
                    probs[v] = prob
                    residual += min(prob, 1 - prob) * support / n
                gain = max(0, min(p, 1 - p) - residual)
                if best is None or gain > best[1]:
                    best = (p, gain, k, probs)
            self.tables[cat] = best

    def base(self, cat):
        return self.tables.get(cat, (self.fallback, 0.0, 0, {}))

    def queue(self, rows):
        org = np.array([r[0] for r in rows])
        prior, values, which = map(
            np.asarray, zip(*(self.base(r[1])[:3] for r in rows), strict=True)
        )
        return org, prior, values, which

    def read(self, rows, queue, policy):
        org, prior, gain, which = queue
        method, budget, rate = POLICIES[policy]
        ask = allocate(prior, gain, org, budget, method)
        fulfilled = ask & (np.random.default_rng(1324).random(len(rows)) < rate)
        scores = prior.copy()
        for i in np.flatnonzero(fulfilled):
            row = rows[i]
            table = self.base(row[1])[3]
            scores[i] = table.get(row[2 + which[i]], prior[i])
        return scores, ask, fulfilled


def organization_stats(org, y, flags):
    _, idx = np.unique(org, return_inverse=True)
    positives = np.bincount(idx, weights=y)
    negatives = np.bincount(idx) - positives
    tp = np.bincount(idx, weights=y * flags)
    fp = np.bincount(idx, weights=(1 - y) * flags)
    supported = (positives > 0) & (negatives > 0)
    rc = tp[supported] / positives[supported]
    bg = fp[supported] / negatives[supported]
    return {
        "both_classes": int(supported.sum()),
        "meet_screen": int(((rc >= 0.8) & (bg <= 0.01)).sum()),
        "macro_recall": float(rc.mean()),
        "macro_background": float(bg.mean()),
    }


def paired_interval(org, delta):
    # Paired cluster bootstrap. Resample whole organizations, keep incident weighting.
    _, idx = np.unique(org, return_inverse=True)
    count = np.bincount(idx)
    sums = np.bincount(idx, weights=delta)
    draw = np.random.default_rng(903).integers(len(count), size=(1000, len(count)))
    diffs = sums[draw].sum(axis=1) / count[draw].sum(axis=1)
    return [float(delta.mean()), *np.quantile(diffs, [0.025, 0.975]).tolist()]


def run():
    raw, rows = incidents()
    train, cal, test = split(rows)
    info = {
        "evidence": raw,
        "split": [
            {"organizations": len({r[0] for r in site}), "incidents": len(site)}
            for site in (train, cal, test)
        ],
    }
    model = Estimator(train)
    cq = model.queue(cal)
    tq = model.queue(test)
    cy = np.array([r[-1] for r in cal])
    y = np.array([r[-1] for r in test])
    org = tq[0]
    first = np.r_[True, np.diff(org) != 0]
    report = {}
    losses = {}
    for key in POLICIES:
        cp, _, _ = model.read(cal, cq, key)
        cutoff = float(np.quantile(cp[cy == 0], 0.99, method="higher"))
        p, asked, answered = model.read(test, tq, key)
        flags = p > cutoff
        losses[key] = (p - y) ** 2
        item = summary(y, p, flags, asked, answered)
        item.update(
            cutoff=cutoff,
            conformal=conformal(cy, cp, y, p),
            organizations=organization_stats(org, y, flags),
            detector=int((asked & (tq[3] == 0)).sum()),
            first=summary(y[first], p[first], flags[first], asked[first], answered[first]),
        )
        report[key] = item
        print(key, item["recall"], item["background_per_100k"], item["brier"], flush=True)
    delta = {
        k: paired_interval(org, losses["value"] - losses[k])
        for k in ("none", "random", "entropy", "risk")
    }
    return {"source": info, "policies": report, "brier_difference": delta}


if __name__ == "__main__":
    (ROOT / "docs/select-guide.json").write_text(
        json.dumps(run(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
