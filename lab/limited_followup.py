"""Local pilot and independent finite audits on previously unused flow collections."""

import json
from hashlib import sha256
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

import duckdb
import numpy as np

from hellix.flow_audit import predict, views
from hellix.limited import Frame, sample, upper_count
from lab.limited_data import DATA, ROOT, digest
from lab.limited_study import DRAWS, keyed

PINS = json.loads((ROOT / "docs/limited-followup-sources.json").read_text())
FORMATS = {
    "ctu": """dur*1000,src_bytes,tot_bytes-src_bytes,tot_pkts,contains(lower(label),'botnet')
 from SRC where contains(lower(label),'botnet') or contains(lower(label),'normal')""",
    "zeek": """duration*1000,orig_ip_bytes,resp_ip_bytes,orig_pkts+resp_pkts,cast(label as integer)
 from SRC""",
    "cic": """"Flow Duration"/1000,"Fwd Packets Length Total","Bwd Packets Length Total",
 "Total Fwd Packets"+"Total Backward Packets",lower(trim(Label))<>'benign' from SRC""",
    "hikari": """flow_duration*1000, "fwd_pkts_payload.tot","bwd_pkts_payload.tot", fwd_pkts_tot+bwd_pkts_tot, Label from SRC""",
    "bccc": """duration*1000,fwd_total_payload_bytes,bwd_total_payload_bytes, packets_count, label='Attack' from SRC where label in ('Attack','Benign')""",
}


def archive(key):
    pin = PINS[key]
    DATA.mkdir(parents=True, exist_ok=True)
    dest = DATA / (key + ".zip")
    if not dest.exists():
        with urlopen(pin["url"], timeout=150) as src:
            data = src.read(pin["bytes"] + 1)
        if sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("Unrecognized archive")
        with dest.open("xb") as out:
            out.write(data)
    if digest(dest) != pin["sha256"]:
        raise ValueError("Archive changed")
    return dest


def extract(db, key):
    db.execute("create or replace temp table flows(t double,a double,b double,p double,y integer)")
    with ZipFile(archive(key)) as z, TemporaryDirectory(dir=DATA) as folder:
        for name in sorted(z.namelist()):
            zeek = key == "zeek"
            if not name.endswith(".csv" if key in ("zeek", "hikari") else ".parquet"):
                continue
            if z.getinfo(name).file_size > 310000000:
                raise ValueError("Oversized table")
            path = Path(folder) / "part"
            path.write_bytes(z.read(name))
            src = path.as_posix().replace("'", "''")
            read = (
                f"read_csv('{src}', delim='|',header=true,nullstr='-',sample_size=-1)"
                if zeek
                else f"read_csv('{src}',header=true,delim=',',sample_size=-1)"
                if key == "hikari"
                else f"read_parquet('{src}')"
            )
            db.execute("insert into flows select " + FORMATS[key].replace("SRC", read))
    db.execute("""create or replace temp table vectors as
        with valid as (select round(t,3) as ms,a,b,p,y,rowid as idx from flows
        where t>=0 and a>=0 and b>=0 and p>=0 and y in (0,1))
        select ms,a,b,p,hash(ms,a,b,p) as h,first(y order by idx) as y,
        count(*) as copies,min(y)<>max(y) as mixed from valid group by ms,a,b,p""")
    raw = db.execute("select count(*) from flows").fetchone()[0]
    valid, n, mixed = db.execute(
        "select sum(copies),count(*),sum(mixed::int) from vectors"
    ).fetchone()
    db.execute(
        "create or replace temp table fresh_vectors as select * from vectors anti join seen using(h)"
    )
    clean = db.execute("select count(*) from fresh_vectors").fetchone()[0]
    data = db.execute("select ms,a,b,p,y from fresh_vectors order by h limit 4096").fetchnumpy()
    db.execute("insert into seen select h from vectors")
    db.execute("drop table flows")
    return (
        np.column_stack([data[k] for k in ("ms", "a", "b", "p")]),
        data["y"],
        {
            "filtered_rows": raw,
            "valid": valid,
            "distinct": n,
            "ambiguous": mixed,
            "prior": n - clean,
            "sampled": len(data["y"]),
        },
    )


def evaluate(pairs, truth, seed):
    frame = Frame.freeze(pairs)
    draw = frame.draw(32, seed)
    labels = {i: bool(truth[i]) for i in draw.targeted}
    report = frame.assess(32, seed, labels)
    wrong = sum(1 for i in draw.candidates if i not in labels and not truth[i])
    n = report["remaining"]
    ok = report["release"]
    unfiltered = sample(range(len(truth)), 32, seed + "/review")
    misses = sum(not truth[i] for i in unfiltered)
    rest = len(truth) - len(unfiltered)
    naive = 100 * upper_count(len(truth), len(unfiltered), misses) <= 15 * rest
    return {
        "all_review": rest if naive else 0,
        "all_wrong": int(len(truth) - truth.sum() - misses) if naive else 0,
        "audits": len(labels),
        "issued": int(ok),
        "pre_direction": int(report["pre_direction"]),
        "pre_direction_reviews": n if report["pre_direction"] else 0,
        "pre_direction_wrong": wrong if report["pre_direction"] else 0,
        "initial": int(report["initial_release"]),
        "low_diversity": int(report["similarity"]["indistinguishable"]),
        "initial_reviews": n if report["initial_release"] else 0,
        "initial_wrong": wrong if report["initial_release"] else 0,
        "veto": int(bool(report["flags"])),
        "identical": int(report["similarity"]["flag"]),
        "joint": int(report["errors"] >= 2),
        "raw_reviews": n,
        "raw_wrong": wrong,
        "review": n if ok else 0,
        "wrong": wrong if ok else 0,
        "unsafe": int(ok and 100 * wrong > 15 * n),
        "bound_passes": int(report["passes_bound"]),
        "bound_failures": int(wrong > report["upper_count"]),
        "deferred": len(truth) - len(labels) - (n if ok else 0),
    }


def experiment(X, y, key):
    features = tuple(views(X))
    trials = {}
    altered = np.array([keyed(key, i) < 0.2 for i in range(len(y))])
    for count in (16, 32):
        history = {"natural": [], "copy": [], "shared": []}
        for j in range(DRAWS):
            seed = f"pilot/{key}/{j}"
            pilot = list(sample(range(len(y)), count, seed))
            targets = np.delete(np.arange(len(y)), sorted(pilot))
            pairs = predict(features, pilot, targets, y[pilot])
            variants = {
                "natural": pairs,
                "copy": [(a, a) for a, _ in pairs],
                "shared": [
                    (-a, -b) if altered[i] else (a, b)
                    for i, (a, b) in zip(targets, pairs, strict=True)
                ],
            }
            for name, signals in variants.items():
                history[name].append(evaluate(signals, y[targets], f"audit/{key}/{j}"))
        trials[str(count)] = {
            name: {k: round(mean(r[k] for r in rows), 4) for k in rows[0]}
            for name, rows in history.items()
        }
    return {"size": len(y), "positive": int(y.sum()), "pilots": trials}


def main():
    result = {"draws": DRAWS, "sources": {}, "targets": {}}
    with duckdb.connect(config={"threads": 1, "memory_limit": "1750MB"}) as db:
        db.execute("create temp table seen(h ubigint)")
        for key in FORMATS:
            X, y, counts = extract(db, key)
            print(key, counts, flush=True)
            result["sources"][key] = counts
            result["targets"][key] = experiment(X, y, key)
    (ROOT / "docs/limited-followup.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
