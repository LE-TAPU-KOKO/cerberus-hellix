"""Evaluate a frozen inductive graph, a matched ablation and delayed online updates."""

import csv
import hashlib
import io
import json
import re
import tarfile
import zipfile
from collections import Counter
from datetime import datetime, timedelta

import numpy as np
from sklearn.metrics import average_precision_score

from hellix.inductive import BASE, encode, head, loss, probabilities, represent, run
from lab.inductive_data import BASE as DATA
from lab.inductive_data import PINS, ROOT, checksum

AUTH = ("enterprise", "linux")
SITES = (*AUTH, "ssh", "wikipedia", "reddit")
FILES = {
    "enterprise": "synthetic_auth_events_180000.csv",
    "linux": "linux_auth_logs_full(new_unbalanced).csv",
}
MONTHS = {b"Dec": 0, b"Jan": 31}
SSH = re.compile(rb" (?:Failed|Accepted) password for (?:invalid user )?(\S+) from (\S+) port ")


def opaque(value):
    return hashlib.sha256(value).digest()[:16]


def dataset(site, stats):
    suffix = "zip" if site in AUTH else "tgz" if site == "ssh" else "prefix"
    path = DATA / (site + "." + suffix)
    if checksum(path) != json.loads(PINS.read_text())[path.name]["sha256"]:
        raise ValueError("Source hash mismatch")
    if site in AUTH:
        with zipfile.ZipFile(path) as archive:
            file = archive.getinfo(FILES[site])
            if file.file_size > 80_000_000:
                raise ValueError("Unexpected source size")
            with archive.open(file) as stream:
                for r in csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline="")):
                    stats["raw"] += 1
                    t = (
                        datetime.fromisoformat(r["timestamp"]) - datetime(2000, 1, 1)
                    ) // timedelta(seconds=1)
                    if site == "enterprise":
                        a, b = r["user_id"], r["src_host"]
                        label = {"False": 0, "True": 1}[r["is_malicious"]]
                    else:
                        a, b = r["username"], r["source_ip"]
                        label = {
                            "normal": 0,
                            "geo_anomaly": 1,
                            "port_scan": 1,
                            "brute_force": 1,
                            "privilege_escalation": 1,
                        }[r["anomaly_label"]]
                    if not (a and b):
                        stats["missing"] += 1
                        continue
                    yield t, a, b, label
    elif site == "ssh":
        with tarfile.open(path) as archive, archive.extractfile("SSH.log") as stream:
            for line in stream:
                stats["raw"] += 1
                m = SSH.search(line)
                if not m:
                    continue
                month, day, clock = line.split(None, 3)[:3]
                h, minute, s = map(int, clock.split(b":"))
                t = (MONTHS[month] + int(day)) * 86400 + 3600 * h + 60 * minute + s
                yield t, opaque(m[1]), opaque(m[2]), -1
    else:
        with path.open("rb") as stream:
            next(stream)
            for row in stream:
                if not row.endswith(b"\n"):
                    break
                stats["raw"] += 1
                a, b, t, label, _ = row.split(b",", 4)
                yield int(float(t)), a, b, int(float(label))


def summarize(scores, flags, groups, truth):
    def cohort(m):
        ok = m & (groups != 2)
        n = int(m.sum())
        marked = int(np.sum(truth[m] == 1))
        background = int(np.sum(truth[m] == 0))
        tp = int(np.sum((truth[m] == 1) & flags[m]))
        labeled = bool(n and (truth[m] >= 0).all())
        return {
            "n": n,
            "scored": int(ok.sum()),
            "flags": int(flags[m].sum()),
            "nll": float(scores[ok].mean()) if ok.any() else None,
            "marked": marked if labeled else None,
            "tp": tp if labeled else None,
            "recall": tp / marked if marked else None,
            "precision": tp / int(flags[m].sum()) if labeled and flags[m].any() else None,
            "background_per_100k": float(flags[m & (truth == 0)].sum()) * 100000 / background
            if background
            else None,
            "ap": float(average_precision_score(truth[ok], scores[ok]))
            if labeled and len(np.unique(truth[ok])) == 2
            else None,
        }

    return {
        key: cohort(m)
        for key, m in {
            "all": groups >= 0,
            "first": groups > 0,
            "peer": groups == 1,
            "unknown": groups == 2,
            "returning": groups == 0,
        }.items()
    }


def weights(file, card):
    path = BASE / file
    if checksum(path) != card["sha256"]:
        raise ValueError("Wrong model artifact")
    with np.load(path, allow_pickle=False) as w:
        return dict(w)


def retention(w, theta):
    with np.load(BASE / "retention.npz", allow_pickle=False) as ref:
        x, y = ref["x"], ref["y"]
    state = represent(x, w)
    z = np.concatenate((state, np.ones((*state.shape[:2], 1))), axis=-1)
    mask = x[:, :, 0, 0] > 0
    return float(loss(probabilities(z, theta), y, mask)[mask.any(1)].mean())


def benchmark(site, card):
    stats = Counter()
    events = list(dataset(site, stats))
    events.sort(key=lambda row: row[0])
    stats["used"] = len(events)
    x, y, t, truth = encode(events)
    del events
    report = {"source": dict(stats), "models": {}}
    for method in ("history", "graph", "calibrated", "continual"):
        ablate = method == "history"
        meta = card["history_only"] if ablate else card
        w = weights("history.npz" if ablate else "graph.npz", meta)
        inputs = x
        if ablate:
            inputs = x.copy()
            inputs[..., 6:] = 0
        s, f, g, params, updates = run(
            inputs,
            y,
            t,
            w,
            meta["thresholds"],
            local=method in ("calibrated", "continual"),
            adapt=method == "continual",
        )
        del inputs
        if not np.isfinite(s).all() or f[g == 2].any():
            raise ValueError("Ineligible prediction")
        rows = summarize(s, f, g, truth)
        report["models"][method] = rows
        print(site, method, rows["all"], flush=True)
        if method == "continual":
            report["adaptation"] = {
                "updates": updates,
                "distance": float(np.linalg.norm(params - head(w))),
                "before": retention(w, head(w)),
                "after": retention(w, params),
            }
    return report


def passes(site, method):
    for cohort in ("all", "first"):
        row = site["models"][method][cohort]
        if (
            not row["marked"]
            or row["recall"] < 0.8
            or row["background_per_100k"] is None
            or row["background_per_100k"] > 1000
        ):
            return False
    return True


def evaluate():
    card = json.loads((BASE / "card.json").read_text())
    reports = {site: benchmark(site, card) for site in SITES}
    eligible = [
        key for key in reports["linux"]["models"] if all(passes(reports[n], key) for n in AUTH)
    ]
    return {"development": card, "external": reports, "eligible": eligible}


if __name__ == "__main__":
    (ROOT / "docs/inductive-results.json").write_text(
        json.dumps(evaluate(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
