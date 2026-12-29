"""Unverified proxy screens. Nothing from these files can provision a native device."""

import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from itertools import groupby

import numpy as np

from hellix.domain import encode, predict, primary
from lab.contact_data import ROOT, rows
from lab.context_eval import metrics


def stamp(s):
    t = datetime.fromisoformat(s)
    return t.astimezone(UTC).replace(tzinfo=None) if t.tzinfo else t


def aggregate(y, first, scores, flags):
    return {
        k: metrics(y[m], scores[m], flags[m])
        for k, m in (("all", np.ones(len(y), bool)), ("first", first))
    }


def binary(labels, first, values):
    y = np.asarray(labels, dtype=int)
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Expected binary outcomes")
    s = np.asarray(values, dtype=float)
    return aggregate(y, np.asarray(first, dtype=bool), s, s == 1)


def login_stream(name):
    if name == "directory":
        attacks = {
            (r["user_id"], stamp(r["event_ts"]) - timedelta(minutes=2))
            for r in rows("labels_ground_truth")
            if r["pattern"] == "account_takeover"
        }
        found = set()
        for r in rows("login_events"):
            user = r["user_id"]
            t = stamp(r["login_ts"])
            incident = (user, t) in attacks
            if incident:
                found.add((user, t))
            yield t, user, r["ip_country"], r["device_id"], int(incident)
        if found != attacks:
            raise ValueError("Incomplete label join")
    elif name == "investigator":
        for r in rows(name):
            if r["event_type"] in ("login_success", "login_failed"):
                yield (
                    stamp(r["timestamp"]),
                    r["account_id"],
                    r["country"],
                    r["device_id"],
                    int(r["is_ato"]),
                )
    else:
        for r in rows(name):
            yield (
                stamp(r["timestamp"]),
                r["user_id"],
                r["location"],
                None,
                {"True": 1, "False": 0}[r["is_attack"]],
            )


def logins(name):
    records = sorted(login_stream(name), key=lambda r: r[0])
    profiles = (
        {r["user_id"]: (stamp(r["signup_date"]), r["home_country"]) for r in rows("users")}
        if name == "directory"
        else {}
    )
    devices = (
        {
            (r["user_id"], r["device_id"]): stamp(r["first_seen_ts"])
            for r in rows("devices")
            if r["first_seen_ts"]
        }
        if name == "directory"
        else {}
    )
    population = defaultdict(set)
    recent_values = []
    reuse_values = []
    first_seen = []
    values = []
    for _, block in groupby(records, key=lambda r: r[0].replace(microsecond=0)):
        group = list(block)
        for t, u, c, d, _ in group:
            known = profiles.get(u)
            registered = devices.get((u, d))
            prior = bool(known and known[0].date() < t.date() and registered and registered < t)
            first_seen.append(prior)
            recent = prior and t - registered < timedelta(days=1) and c != known[1]
            shared = d and len(population[d]) - int(u in population[d]) >= 3
            values.append(int(bool(recent or shared)) if d else np.nan)
            recent_values.append(int(recent) if prior else np.nan)
            reuse_values.append(int(shared) if d else np.nan)
        for _, u, _, d, _ in group:
            if d:
                population[d].add(u)
    x = np.asarray(
        list(
            encode(
                (int((t - datetime(2000, 1, 1)).total_seconds()), u, c, d)
                for t, u, c, d, _ in records
            )
        ),
        dtype=np.float32,
    )
    y = np.array([r[4] for r in records])
    first = x[:, 0] == 1
    score, _ = predict(primary(), x)
    return {
        "prior_device_records": sum(first_seen),
        "prior_first": int(np.sum(first & first_seen)),
        "behavior": aggregate(y, first, score, score > primary()["cutoff"]),
        "proxy": binary(y, first, values),
        "diagnostic_recent": binary(y, first, recent_values),
        "diagnostic_reuse": binary(y, first, reuse_values),
    }


def slice_access(records):
    labels = []
    seen = set()
    first = []
    proxies = []
    for _, block in groupby(
        sorted(records, key=lambda r: r[0]), key=lambda r: r[0].replace(microsecond=0)
    ):
        group = list(block)
        for t, u, flag, label in group:
            labels.append(label)
            first.append(u not in seen)
            proxies.append(flag)
        seen.update(u for _, u, _, _ in group)
    return binary(labels, first, proxies)


def ehr():
    profiles = {
        r["user_id"]: (stamp(r["hire_date"]), r["role"], r["department"])
        for r in rows("ehr", "user_profiles.csv")
    }
    for r in rows("ehr", "ehr_access_log.csv"):
        t, u = stamp(r["timestamp"]), r["user_id"]
        p = profiles.get(u)
        flag = (r["role"], r["department"]) != p[1:] if p and p[0].date() < t.date() else np.nan
        yield t, u, flag, int(r["is_malicious"])


def pay():
    for r in rows("pay", "transactions_test.csv"):
        yield (
            stamp(r["transaction_time"]),
            r["customer_id"],
            0 <= float(r["account_age_days"]) < 1 and int(r["kyc_level"]) == 1,
            int(r["is_fraud"]),
        )


def baf():
    import shutil
    import zipfile
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import duckdb

    from lab.contact_data import BASE, PINS, digest

    path = BASE / "baf.zip"
    if digest(path) != json.loads(PINS.read_text())[path.name]["sha256"]:
        raise ValueError("Changed input")
    with TemporaryDirectory(dir=BASE) as temp, zipfile.ZipFile(path) as z, duckdb.connect() as db:
        csv = Path(temp) / "base.csv"
        with z.open("Base.csv") as src, csv.open("wb") as f:
            shutil.copyfileobj(src, f)
        a = db.execute(
            "select fraud_bool::int as y, device_distinct_emails_8w::int as n from read_csv_auto(?)",
            [str(csv)],
        ).fetchnumpy()
        s = np.where(a["n"] < 0, np.nan, (a["n"] >= 3).astype(float))
        return {"all": metrics(a["y"], s, s == 1), "maximum_emails": int(a["n"].max())}


if __name__ == "__main__":
    result = {k: logins(k) for k in ("directory", "investigator", "manager")}
    result.update(
        ehr={"proxy": slice_access(ehr())}, pay={"proxy": slice_access(pay())}, baf={"proxy": baf()}
    )
    for k, v in result.items():
        print(k, v["proxy"].get("first", v["proxy"]["all"]))
    (ROOT / "docs/contact-public.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
