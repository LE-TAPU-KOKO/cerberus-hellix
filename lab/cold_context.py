"""Secondary experiment with cohort context. Session profiles are not device IDs."""

import csv
import io
import json
import math
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime, timedelta
from itertools import groupby

import numpy as np

from hellix.inductive import backoff, blocks, load
from lab.inductive_data import BASE, ROOT, checksum
from lab.inductive_eval import summarize

URL = "https://www.kaggle.com/api/v1/datasets/download/"
FILES = {
    "sessions": ("mmumairkhattak/login-anomaly-dataset", "login_anomaly_dataset.csv"),
    "cloud": ("geoffreyduru/multi-cloud-user-authentication-session-logs-data", "session_logs.csv"),
}


def data(site):
    slug, filename = FILES[site]
    path = BASE / (site + ".zip")
    if not path.exists():
        BASE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL + slug + "?datasetVersionNumber=1", timeout=60) as r:
            path.write_bytes(r.read(8000000))
    expected = ROOT / "docs/cold-context.json"
    if expected.exists() and json.loads(expected.read_text())[site]["sha256"] != checksum(path):
        raise ValueError("Context study inputs changed")
    with zipfile.ZipFile(path) as archive:
        if archive.getinfo(filename).file_size > 8_000_000:
            raise ValueError("Context archive too large")
        with archive.open(filename) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                if site == "cloud":
                    stamp = datetime.strptime(row["timestamp"], "%m/%d/%Y %H:%M")
                    peer = row["ip_address"]
                    coarse = (row["cloud_provider"], row["auth_method"])
                    label = row["anomaly_flag"]
                else:
                    stamp = datetime.fromisoformat(row["timestamp"])
                    coarse = (row["device_type"], row["operating_system"])
                    peer = (*coarse, row["browser"], row["country"])
                    label = row["anomaly"]
                if not row["user_id"] or not peer or not all(coarse):
                    raise ValueError("Incomplete context")
                t = (stamp - datetime(2000, 1, 1)) // timedelta(seconds=1)
                yield (
                    t,
                    row["user_id"],
                    peer,
                    coarse,
                    {"0": 0, "1": 1, "normal": 0, "suspicious": 1, "malicious": 1}[label.lower()],
                )


def population(rows):
    pair = Counter()
    count = 0
    score = []
    for _, group in groupby(rows, key=lambda r: r[0]):
        batch = list(group)
        tokens = [(coarse, t // 3600 % 24) for t, a, b, coarse in batch]
        # Fixed unseen mass, no test-wide dictionary.
        score.extend(math.log((count + 24) / (1 + pair[k])) for k in tokens)
        pair.update(tokens)
        count += len(batch)
    return np.asarray(score)


def evaluate(site):
    entries = sorted(data(site), key=lambda x: x[0])
    truth = np.array([e[-1] for e in entries])
    rows = [row[:-1] for row in entries]
    times = np.array([r[0] for r in rows])
    w, thresholds = load()
    result = {"sha256": checksum(BASE / (site + ".zip")), "events": len(rows), "models": {}}
    for online in (False, True):
        pairs = list(backoff(rows, w, thresholds, online))
        for ix, name in enumerate(("peer", "backoff")):
            s, f, g = zip(*(p[ix] for p in pairs), strict=True)
            key = ("continual_" if online else "") + name
            result["models"][key] = summarize(np.asarray(s), np.asarray(f), np.asarray(g), truth)[
                "first"
            ]
    cold = np.asarray(g) > 0
    prior = population(rows)
    flags = np.zeros(len(rows), bool)
    history = []
    for span in blocks(times):
        if len(history) >= 128:
            flags[span] = prior[span] > np.quantile(history, 0.99, method="higher")
        history.extend(prior[span][cold[span]])
    result["models"]["population"] = summarize(prior, flags, cold.astype(int), truth)["first"]
    # Group/hour frequency is a different task with an unnormalized rarity score.
    result["models"]["population"]["nll"] = None
    return result


if __name__ == "__main__":
    result = {name: evaluate(name) for name in FILES}
    print(json.dumps(result, indent=2))
    (ROOT / "docs/cold-context.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
