"""Held-out defensive flow classification. No operational traffic or network targets."""

import json

import duckdb
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier

from lab.limited_data import ROOT, verified
from lab.limited_study import DRAWS, keyed, trial

FEATURES = [
    "L4_DST_PORT",
    "PROTOCOL",
    "L7_PROTO",
    "IN_BYTES",
    "OUT_BYTES",
    "IN_PKTS",
    "OUT_PKTS",
    "TCP_FLAGS",
    "FLOW_DURATION_MILLISECONDS",
]
ORDER = ("nfunswnb15", "nfbotiot", "nftoniot", "nf-cse-cic-ids2018")


def table(db, key):
    path = verified(key).as_posix().replace("'", "''")
    cols = ", ".join(FEATURES)
    # Use one schema for every collection, including hash input types.
    typed = ",".join(f"cast({f} as double) {f}" for f in FEATURES)
    db.execute(f"""create or replace temp table current_flows as
        with t as (select {typed},Label,file_row_number as idx from read_parquet('{path}', file_row_number=true))
        select {cols},hash({cols}) as fingerprint, first(Label order by idx) as y,
        count(*) as copies, min(Label)<>max(Label) as mixed
        from t group by {cols}""")
    raw, distinct, mixed = db.execute(
        "select sum(copies),count(*),sum(mixed::int) from current_flows"
    ).fetchone()
    # Exclude even overlaps with vectors that did not make a previous sample.
    db.execute(
        "create or replace temp view fresh as select * from current_flows anti join seen using(fingerprint)"
    )
    clean = db.execute("select count(*) from fresh").fetchone()[0]
    sql = f"select {cols},y from fresh "
    if key == ORDER[0]:
        sql += "qualify row_number() over(partition by y order by fingerprint)<=30000 order by y,fingerprint"
    else:
        sql += "order by fingerprint limit 4096"
    rows = db.execute(sql).fetchnumpy()
    if key != ORDER[-1]:
        db.execute("insert into seen select fingerprint from current_flows")
    X = np.column_stack([rows[f] for f in FEATURES])
    y = rows["y"]
    assert np.isfinite(X).all() and set(y) <= {0, 1}
    return (
        X,
        y,
        {
            "raw": raw,
            "distinct": distinct,
            "ambiguous": mixed,
            "prior": distinct - clean,
            "sampled": len(y),
        },
    )


def train(X, y):
    rf = RandomForestClassifier(n_estimators=120, min_samples_leaf=4, random_state=19, n_jobs=1)
    gb = HistGradientBoostingClassifier(max_iter=100, early_stopping=False, random_state=19)
    rf.fit(X[::2], y[::2])
    gb.fit(X[1::2], y[1::2])
    return rf, gb


def signed(v):
    return int(100 * max(v, 1 - v)) * (1 if v >= 0.5 else -1)


def study():
    result = {"draws": DRAWS, "features": FEATURES, "sources": {}, "targets": {}}
    with duckdb.connect(config={"threads": 3, "memory_limit": "1750MB"}) as db:
        db.execute("create temp table seen(fingerprint ubigint)")
        for key in ORDER:
            X, y, counts = table(db, key)
            result["sources"][key] = counts
            print(key, counts, flush=True)
            if key == ORDER[0]:
                models = train(X, y)
                result["training_positive"] = int(y.sum())
                continue
            pairs = list(
                zip(
                    *([signed(v) for v in model.predict_proba(X)[:, 1]] for model in models),
                    strict=True,
                )
            )
            truth = [bool(v) for v in y]
            variants = {
                "natural": pairs,
                "copy": [(a, a) for a, _ in pairs],
                "shared": [
                    (-a, -b) if keyed(key, i) < 0.2 else (a, b) for i, (a, b) in enumerate(pairs)
                ],
                "reverse": [(-a, -b) for a, b in pairs],
            }
            result["targets"][key] = {
                name: trial(rows, truth, key) for name, rows in variants.items()
            }
    return result


if __name__ == "__main__":
    (ROOT / "docs/limited-public.json").write_text(
        json.dumps(study(), indent=2) + "\n", encoding="utf8"
    )
