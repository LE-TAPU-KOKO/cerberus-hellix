"""Follow-up triage experiment on organizations entirely absent from GUIDE_Test."""

import json
import shutil
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import numpy as np
from lightgbm import LGBMClassifier

from hellix.selective import allocate
from lab.select_data import BASE, ROOT, checked
from lab.select_guide import organization_stats, paired_interval, split
from lab.select_metrics import POLICIES, conformal, summary


def extract():
    with (
        tempfile.TemporaryDirectory(dir=BASE) as tmp,
        duckdb.connect(config={"threads": 4, "memory_limit": "2GB"}) as db,
        zipfile.ZipFile(checked("guide.zip")) as archive,
    ):
        db.execute("SET temp_directory = ?", [tmp])
        result = []
        counts = []
        for source in ["Test", "Train"]:
            target = Path(tmp) / "input.csv"
            entry = archive.getinfo("GUIDE_" + source + ".csv")
            if entry.file_size > 2_500_000_000:
                raise ValueError("Unexpected size")
            with archive.open(entry) as f, target.open("wb") as out:
                shutil.copyfileobj(f, out, 1024**2)
            exclude = (
                "" if source == "Test" else " WHERE OrgId::BIGINT NOT IN (SELECT org FROM spent)"
            )
            db.execute(
                """CREATE OR REPLACE TEMP TABLE events AS SELECT OrgId::BIGINT org,IncidentId::BIGINT incident,
            AlertId::BIGINT alert,Timestamp::TIMESTAMP stamp,Category cat,DetectorId::INTEGER detector,
            IncidentGrade grade,EntityType kind,EvidenceRole role_name
            FROM read_csv(?,header=true,all_varchar=true)"""
                + exclude,
                [str(target)],
            )
            if source == "Test":
                db.execute("CREATE TEMP TABLE spent AS SELECT DISTINCT org FROM events")
            else:
                if db.sql("SELECT COUNT(*) FROM events JOIN spent USING(org)").fetchone()[0]:
                    raise ValueError("Organization leak")
            counts.append(db.sql("SELECT COUNT(*) FROM events").fetchone()[0])
            rows = db.sql("""WITH labels AS (
            SELECT org,incident, MIN(grade) grade FROM events GROUP BY org,incident
            HAVING COUNT(DISTINCT grade)=1 AND COUNT(grade)=COUNT(*)
            AND MIN(grade) IN ('TruePositive','FalsePositive','BenignPositive')),
            alerts AS (SELECT org,incident,alert,MIN(stamp) stamp,MIN(cat) cat, MIN(detector) det,
            COUNT(*) n,COUNT(DISTINCT kind) nk, COUNT(DISTINCT role_name) nr,
            COUNTIF(kind='User') users,COUNTIF(kind='Ip') ips,COUNTIF(kind='Machine') devices,
            COUNTIF(kind='Url') links,COUNTIF(kind='File') files,COUNTIF(kind='Process') processes,
            COUNTIF(kind='MailMessage') emails,COUNTIF(role_name='Impacted') impacted
            FROM events GROUP BY org,incident,alert),
            first_alert AS (SELECT * FROM alerts QUALIFY row_number() OVER
            (PARTITION BY org,incident ORDER BY stamp,alert)=1)
            SELECT org,cat,det,hour(stamp),n,nk,nr,users,ips,devices,links,files,processes,emails,impacted,
            CAST(grade='TruePositive' AS INTEGER) y FROM first_alert
            JOIN labels USING(org,incident) ORDER BY org,stamp,incident""").fetchall()
            print(source, counts[-1], len(rows), flush=True)
            result.append(rows)
        return counts, result


class Bundle:
    def __init__(self, train):
        self.vocab = [
            {k: i + 1 for i, k in enumerate(sorted({r[j] for r in train}))} for j in (1, 2)
        ]
        n = Counter(r[0] for r in train)
        w = np.array([1 / np.sqrt(n[r[0]]) for r in train])
        w /= w.mean()
        self.models = []
        for full in [False, True]:
            clf = LGBMClassifier(
                n_estimators=120,
                num_leaves=24,
                learning_rate=0.06,
                min_child_samples=80,
                reg_lambda=1.0,
                random_state=71,
                deterministic=True,
                force_col_wise=True,
                n_jobs=3,
                verbosity=-1,
            )
            clf.fit(
                self.matrix(train, full),
                np.array([r[-1] for r in train]),
                sample_weight=w,
                categorical_feature=[0, 1],
            )
            self.models.append(clf.booster_)

    def matrix(self, rows, full):
        return np.array(
            [
                [self.vocab[0].get(r[1], 0), self.vocab[1].get(r[2], 0), *r[3 : -1 if full else 4]]
                for r in rows
            ],
            dtype=float,
        )

    def predict(self, rows, full=False):
        return self.models[int(full)].predict(self.matrix(rows, full), num_threads=3)


def expected(model, rows):
    a, b = model.predict(rows), model.predict(rows, True)
    y = np.array([r[-1] for r in rows])
    diff = (a - y) ** 2 - (b - y) ** 2
    cells = defaultdict(list)
    for row, p, d in zip(rows, a, diff, strict=True):
        cells[row[2], int(10 * p)].append(d)
    mean = float(diff.mean())
    return {
        key: (sum(values) + 40 * mean) / (len(values) + 40) for key, values in cells.items()
    }, mean


def retrieve(model, table, rows, *, pooled=False):
    org = np.array([r[0] for r in rows])
    base = model.predict(rows)
    gain = [table[0].get((r[2], int(p * 10)), table[1]) for r, p in zip(rows, base, strict=True)]
    outputs = {}
    for key, (method, budget, rate) in POLICIES.items():
        request = allocate(base, gain, np.zeros_like(org) if pooled else org, budget, method)
        reply = request & (np.random.default_rng(1331).random(len(rows)) < rate)
        p = base.copy()
        if reply.any():
            p[reply] = model.predict([rows[i] for i in np.flatnonzero(reply)], True)
        outputs[key] = (p, request, reply)
    return org, outputs


def run():
    counts, (development, test) = extract()
    train, utility, cal = split(development)
    model = Bundle(train)
    table = expected(model, utility)
    _, ref = retrieve(model, table, cal)
    org, outputs = retrieve(model, table, test)
    cy = np.array([r[-1] for r in cal])
    y = np.array([r[-1] for r in test])
    first = np.r_[True, org[1:] != org[:-1]]
    policies = {}
    for key, (p, asked, answered) in outputs.items():
        cp = ref[key][0]
        cutoff = float(np.quantile(cp[cy == 0], 0.99, method="higher"))
        flags = p > cutoff
        item = summary(y, p, flags, asked, answered)
        item.update(
            cutoff=cutoff,
            conformal=conformal(cy, cp, y, p),
            organizations=organization_stats(org, y, flags),
            first=summary(y[first], p[first], flags[first], asked[first], answered[first]),
        )
        policies[key] = item
        print(key, item["tp"], item["background_per_100k"], item["brier"], flush=True)
    outages = {}
    for key in ("outage", "missing"):
        p, a, b = outputs[key]
        outages[key] = summary(y, p, p > policies["value"]["cutoff"], a, b)
    _, pc = retrieve(model, table, cal, pooled=True)
    _, pt = retrieve(model, table, test, pooled=True)
    follow = {}
    for key in ("random", "risk", "entropy", "value"):
        p, a, b = pt[key]
        cutoff = float(np.quantile(pc[key][0][cy == 0], 0.99, method="higher"))
        follow[key] = summary(y, p, p > cutoff, a, b)
        follow[key]["sites_asked"] = len(np.unique(org[a]))
    follow["sites_under_five"] = int((np.unique(org, return_counts=True)[1] < 5).sum())
    diff = {
        k: paired_interval(org, (outputs["value"][0] - y) ** 2 - (outputs[k][0] - y) ** 2)
        for k in ("none", "random", "entropy", "risk")
    }
    return {
        "source": {
            "evidence": counts,
            "split": [
                {"organizations": len({r[0] for r in group}), "incidents": len(group)}
                for group in (train, utility, cal, test)
            ],
        },
        "policies": policies,
        "pooled_followup": follow,
        "unexpected": outages,
        "brier_difference": diff,
    }


if __name__ == "__main__":
    (ROOT / "docs/select-transfer.json").write_text(
        json.dumps(run(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
