"""Two additional publications with a locked model. Avoid counting parallel translations."""

import csv
import io
import json
import urllib.request
import zipfile
from bisect import bisect_left, insort
from collections import defaultdict
from datetime import datetime
from itertools import groupby
from operator import itemgetter

import numpy as np

from lab.context_eval import metrics
from lab.domain_data import BASE
from lab.domain_eval import MODEL, checksum, encode, predict, sec

INPUTS = {
    "game": (
        "prajwalnayakat/ueba-insider-threat-and-attack-detection",
        "32d88e9fc7356a768f849b1fea84122c8afb52ff7722568e27ead843dcb2c4f9",
    ),
    "soc": (
        "mtmnq2025/cybersecurity-soc-siem-attack-logs-100k-sample",
        "9c36e1c2c6cbf8e18323a7fb20d2bd0199d5aa3d9b3a9183b691814c3e9d4c31",
    ),
}


def streams(source):
    slug, pin = INPUTS[source]
    path = BASE / (source + ".zip")
    if not path.exists():
        BASE.mkdir(parents=True, exist_ok=True)
        url = "https://www.kaggle.com/api/v1/datasets/download/" + slug + "?datasetVersionNumber=1"
        with urllib.request.urlopen(url, timeout=80) as f:
            path.write_bytes(f.read(20_000_000))
    if checksum(path) != pin:
        raise ValueError("Unexpected data")
    sites = defaultdict(list)
    with zipfile.ZipFile(path) as z:
        if source == "game":
            with z.open("game_admin_logs.csv") as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                    if r["action"] == "login":
                        ip = r["ip_address"]
                        sites[0].append(
                            (
                                sec(datetime.fromisoformat(r["timestamp"])),
                                r["admin_id"],
                                ip.rpartition(".")[0],
                                ip,
                                int(r["is_attack"]),
                            )
                        )
        else:
            from pathlib import Path
            from tempfile import TemporaryDirectory

            import duckdb

            with TemporaryDirectory(dir=BASE) as tmp, duckdb.connect() as db:
                p = Path(tmp) / "data.parquet"
                p.write_bytes(z.read("output_sample/en/auth_events.parquet"))
                for t, u, site, ip, device, y in db.execute(
                    "select epoch(event_ts_utc), user_id, site_id,src_ip_synthetic,endpoint_id,is_attack_chain from read_parquet(?)",
                    [str(p)],
                ).fetchall():
                    sites[site].append(
                        (int(t) - 946684800, u, ip.rpartition(".")[0], str(device), int(y))
                    )
    return [sorted(rows, key=itemgetter(0)) for rows in sites.values()]


def ranks(times, first, scores):
    history = {True: [], False: []}
    flags = []
    for _, group in groupby(zip(times, first, scores, strict=True), key=itemgetter(0)):
        block = list(group)
        for _, new, value in block:
            past = history[bool(new)]
            count = len(past) - bisect_left(past, value)
            flags.append(100 * (count + 1) <= len(past) + 1)
        for _, new, value in block:
            insort(history[bool(new)], value)
    return np.array(flags)


def compare(rows, cards):
    x = np.asarray(list(encode(r[:4] for r in rows)), dtype=np.float32)
    y = np.array([r[-1] for r in rows])
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Nonbinary truth")
    first = x[:, 0] == 1
    methods = {}
    for k, c in cards.items():
        s = predict(c, x)[0]
        methods[k] = s, s > c["cutoff"]
        if k == "joint":
            methods["rank"] = s, ranks([r[0] for r in rows], first, s)
    return y, first, methods


def summarize(sites):
    y = np.concatenate([v[0] for v in sites])
    first = np.concatenate([v[1] for v in sites])
    out = {}
    for k in sites[0][2]:
        scores, flags = [np.concatenate([v[2][k][i] for v in sites]) for i in range(2)]
        out[k] = {
            "all": metrics(y, scores, flags),
            "first": metrics(y[first], scores[first], flags[first]),
        }
    return out


def passed(row):
    return all(
        v["recall"] is not None
        and v["recall"] >= 0.8
        and v["background_per_100k"] is not None
        and v["background_per_100k"] <= 1000
        for v in row.values()
    )


def study(source, cards):
    results = [compare(rows, cards) for rows in streams(source)]
    combined = summarize(results)
    per_site = [summarize([r]) for r in results]
    return {
        "sites": len(results),
        "pooled": combined,
        "passed": {m: sum(passed(v[m]) for v in per_site) for m in combined},
        "by_site": [s["joint"] for s in per_site],
    }


if __name__ == "__main__":
    cards = json.loads(MODEL.read_text())
    if (
        checksum(MODEL)
        != json.loads(MODEL.with_name("domain-results.json").read_text())["model_sha256"]
    ):
        raise ValueError("Card has changed")
    report = {"model_sha256": checksum(MODEL)}
    for source in INPUTS:
        report[source] = study(source, cards)
        print(source, report[source]["sites"], report[source]["pooled"]["joint"])
    MODEL.with_name("domain-extra.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
