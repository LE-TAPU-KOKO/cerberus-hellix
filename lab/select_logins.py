"""Counterfactual retrieval of archived proxy fields. No live verification."""

import csv
import json
from collections import defaultdict
from datetime import datetime
from itertools import groupby

import numpy as np

from hellix.selective import Channel, allocate
from lab.select_data import ROOT, checked
from lab.select_metrics import POLICIES, summary

CHANNELS = {
    "finn": Channel("challenge", 0.8, 0.005),
    "master": Channel("device", 0.7, 0.05),
    "brady": Channel("typing", 0.5, 0.03),
    "anom": Channel("outcome", 0.6, 0.10),
}


def optional(site, r):
    if site == "finn":
        return {
            "passed": "consistent",
            "incorrect_answer_entered": "conflict",
            "denied_by_user": "conflict",
        }.get(r["login_challenge_status"], "unavailable")
    if site == "master":
        if not r["device"] or not r["trusted_devices"]:
            return "unavailable"
        conflict = r["device"] not in [x.strip() for x in r["trusted_devices"].split(",")]
    elif site == "brady":
        conflict = not 20 <= float(r["typing_speed_wpm"]) <= 100
    else:
        conflict = float(r["login_success"]) == 0
    return "conflict" if conflict else "consistent"


def public_rows(site):
    with checked(site + ".csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if site == "anom" and r["event_type"] != "login":
                continue
            time = r.get("login_timestamp") or r.get("timestamp") or r["login_time"]
            user = r.get("user_hash") or r["user_id"]
            place = r[{"finn": "ip_country_anonymized", "anom": "country"}.get(site, "city")]
            yield datetime.fromisoformat(time).replace(microsecond=0), user, place, r


def priors(rows):
    counts = defaultdict(int)
    places = defaultdict(set)
    for stamp, group in groupby(rows, key=lambda r: r[0]):
        batch = list(group)
        for _, u, place, _ in batch:
            odds = 0.02 / 0.98
            if not 6 <= stamp.hour < 22:
                odds *= 3
            if place and counts[u] >= 3 and place not in places[u]:
                odds *= 4
            yield odds / (1 + odds), counts[u] == 0
        for _, u, place, _ in batch:
            counts[u] += 1
            if place:
                places[u].add(place)


def evaluate(site):
    channel = CHANNELS[site]
    rows = sorted(public_rows(site), key=lambda r: r[0])
    prior, first = map(np.asarray, zip(*priors(rows), strict=True))
    n = len(prior)
    gain = np.array([channel.value(x) for x in prior])
    result = {"method": channel.name, "accounts": len({r[1] for r in rows}), "all": {}, "first": {}}
    availability = np.random.default_rng(987).random(n)
    for key, (method, budget, rate) in POLICIES.items():
        asked = allocate(prior, gain, np.zeros(n), budget, method)
        final = prior.copy()
        replied = np.zeros(n, dtype=bool)
        for i in np.flatnonzero(asked & (availability < rate)):
            signal = optional(site, rows[i][3])
            replied[i] = signal != "unavailable"
            final[i] = channel.update(prior[i], signal)
        y = np.array(
            [
                int(float(r.get("is_suspicious") or r.get("is_anomaly") or r["is_anomalous"]))
                for _, _, _, r in rows
            ]
        )
        for name, mask in [("first", first), ("all", np.ones(n, dtype=bool))]:
            result[name][key] = summary(
                y[mask], final[mask], final[mask] >= 0.5, asked[mask], replied[mask]
            )
    return result


if __name__ == "__main__":
    report = {s: evaluate(s) for s in CHANNELS}
    for site, v in report.items():
        print(site, v["accounts"], v["first"]["value"], v["all"]["value"], flush=True)
    (ROOT / "docs/select-logins.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
