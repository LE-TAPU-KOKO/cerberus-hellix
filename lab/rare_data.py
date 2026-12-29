"""Pinned offline flow measurements. No packets, payloads or identity features."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

import duckdb
import numpy as np

from lab.limited_data import ROOT, digest
from lab.limited_followup import FORMATS, extract

CACHE = ROOT / ".hellix/rare"
PINS = json.loads((ROOT / "docs/rare-sources.json").read_text())
ORDER = ("sdn", "iot", "lab", "lu", "lit")
FIELDS = {
    "sdn": """"Flow Duration"/1000,"TotLen Fwd Pkts","TotLen Bwd Pkts","Tot Fwd Pkts"+"Tot Bwd Pkts",trim(Label)<>'Normal',trim(Label) from SRC""",
    "iot": """Flow_Duration/1000,TotLen_Fwd_Pkts,TotLen_Bwd_Pkts,Tot_Fwd_Pkts+Tot_Bwd_Pkts,trim(Label)='Anomaly',trim(Cat) from SRC where trim(Label) in ('Normal','Anomaly')""",
    "lab": """bidirectional_duration_ms,src2dst_bytes,dst2src_bytes,bidirectional_packets,Label,trim(Attack_type) from SRC where Label in (0,1)""",
    "lu": """duration*1000,bytes_out,bytes_in,num_pkts_in::bigint+num_pkts_out,label='malicious','untyped' from SRC where label in ('malicious','benign')""",
    "lit": """td*1000,ibyt,0,ipkt,Label<>'Benign',Label from SRC""",
}


def source(key):
    info = PINS[key]
    dest = CACHE / info["file"]
    if not dest.exists():
        with urlopen(info["url"], timeout=120) as src:
            data = src.read(info["bytes"] + 1)
        from hashlib import sha256

        if sha256(data).hexdigest() != info["sha256"]:
            raise ValueError("New archive version")
        with dest.open("xb") as f:
            f.write(data)
    if dest.stat().st_size != info["bytes"] or digest(dest) != info["sha256"]:
        raise ValueError("Unrecognized dataset")
    return dest


def ingest(db, key):
    db.execute(
        "create or replace temp table raw(t double,a double,b double,p double,y integer,tag varchar)"
    )

    def insert(path, csv=False):
        path = path.as_posix().replace("'", "''")
        table = (
            f"read_csv('{path}',header=true,delim=',',quote=chr(34),escape=chr(34),sample_size=60000)"
            if csv
            else f"read_parquet('{path}')"
        )
        db.execute("insert into raw select " + FIELDS[key].replace("SRC", table))

    file = source(key)
    if file.suffix == ".parquet":
        insert(file)
    else:
        with ZipFile(file) as z, TemporaryDirectory(dir=CACHE) as folder:
            for name in sorted(z.namelist()):
                if not name.endswith((".parquet", ".csv")):
                    continue
                if z.getinfo(name).file_size > 350000000:
                    raise ValueError("Oversized table")
                temp = Path(folder) / "table"
                temp.write_bytes(z.read(name))
                insert(temp, name.endswith(".csv"))
    raw = db.execute("select count(*) from raw").fetchone()[0]
    db.execute("""create or replace temp table all_keys as
        with valid as (select round(t,3) ms,a,b,p,y,tag from raw where
        t>=0 and a>=0 and b>=0 and p>=0 and isfinite(t+a+b+p) and p=trunc(p) and y in (0,1))
        select ms,a,b,p,hash(ms,a,b,p) h,min(y) y,
        case when min(tag)=max(tag) then min(tag) else 'mixed' end as tag,
        count(*) copies,min(y)<>max(y) mixed from valid group by ms,a,b,p""")
    db.execute("drop table raw")
    valid, n, mixed = db.execute(
        "select sum(copies),count(*),sum(mixed::int) from all_keys"
    ).fetchone()
    db.execute(
        "create or replace temp table unseen as select * from all_keys anti join seen using(h) where not mixed"
    )
    clean, positive = db.execute("select count(*),sum(y) from unseen").fetchone()
    db.execute("insert into seen select h from all_keys")
    # A prefix per class suffices for both batches. Never reorder using the class.
    parts = [
        db.execute(
            f"select ms,a,b,p,h,y,tag from unseen where y={y} order by h limit 4096"
        ).fetchnumpy()
        for y in (0, 1)
    ]
    data = {k: np.concatenate([part[k] for part in parts]) for k in parts[0]}
    idx = np.argsort(data["h"])
    x = np.column_stack([data[k] for k in ("ms", "a", "b", "p")])[idx]
    families = np.asarray(data["tag"], dtype=str)[idx]
    labels = data["y"][idx]
    if len(labels) < 128 or not positive or positive == clean:
        raise ValueError(f"Insufficient binary data in {key}")
    np.savez(CACHE / (key + ".npz"), X=x, y=labels, families=families)
    return {
        "input": raw,
        "valid": valid,
        "distinct": n,
        "conflicting": mixed,
        "overlap": n - mixed - clean,
        "eligible": clean,
        "positive": positive,
    }


def batches(key):
    with np.load(CACHE / (key + ".npz"), allow_pickle=False) as data:
        X, y, f = data["X"], data["y"], data["families"]
    yield "natural", X[:4096], y[:4096], f[:4096]
    a, b = np.flatnonzero(y), np.flatnonzero(y == 0)
    n = min(len(a), len(b) // 99, 40)
    if n >= 10:
        idx = np.sort(np.r_[a[:n], b[: 99 * n]])
        yield "scarce", X[idx], y[idx], f[idx]


def prepare():
    CACHE.mkdir(exist_ok=True, parents=True)
    counts = {}
    with duckdb.connect(config={"threads": 2, "memory_limit": "2200MB"}) as db:
        db.execute("create temp table seen(h ubigint)")
        old = []
        for key in FORMATS:
            X, _, _ = extract(db, key)
            if key in ("ctu", "zeek", "cic"):
                old.append(X)
        np.save(CACHE / "development.npy", np.stack(old))
        print("Unlabeled training matrix", np.stack(old).shape, flush=True)
        for key in ORDER:
            counts[key] = ingest(db, key)
            print(key, counts[key], flush=True)
    hashes = {k: digest(CACHE / (k + ".npz")) for k in ORDER}
    manifest = {
        "sources": counts,
        "development": digest(CACHE / "development.npy"),
        "batches": hashes,
    }
    path = ROOT / "docs/rare-inputs.json"
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise ValueError("Prepared datasets changed")
    path.write_text(json.dumps(manifest, indent=2) + "\n")


def verify_data():
    info = json.loads((ROOT / "docs/rare-inputs.json").read_text())
    if digest(CACHE / "development.npy") != info["development"] or any(
        digest(CACHE / (k + ".npz")) != info["batches"][k] for k in ORDER
    ):
        raise ValueError("Prepared datasets changed")


if __name__ == "__main__":
    prepare()
