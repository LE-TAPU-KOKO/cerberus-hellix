"""Unseen-source replay with a separate, explicitly unverified feature path."""

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby

import numpy as np
from sklearn.metrics import average_precision_score

from hellix.context import combine, contributions
from hellix.inductive import blocks, load, stream_scores
from lab.cold_context import population
from lab.context_data import ROOT, records


@dataclass(frozen=True)
class Row:
    t: int
    actor: str
    peer: str
    group: str
    age: float | None = None
    privileged: bool | None = None
    mismatch: bool | None = None
    precise: bool = True
    known_id: bool = True
    label: int = -1


def seconds(value):
    return int((datetime.fromisoformat(value) - datetime(2000, 1, 1)).total_seconds())


def iam(stats):
    data = []
    for r in records("iam"):
        stats["raw"] += 1
        action = r["action"]
        if action in ("create_user", "delete_user") and r["action_target"].startswith("<user:"):
            data.append((r["timestamp"], action, r["action_target"], "", "", False))
        elif (
            action == "log_in"
            and r["event_source"] == "login_portal"
            and r["actor"].startswith("<user:")
        ):
            data.append(
                (
                    r["timestamp"],
                    action,
                    r["actor"],
                    r["geo_ip"],
                    r["os_family"],
                    bool(r["browser_family"]),
                )
            )
    created = {}
    for stamp, rows in groupby(sorted(data), key=lambda r: r[0]):
        t = seconds(stamp)
        additions = set()
        deleted = set()
        for _, act, user, ip, os, browser in rows:
            if act == "create_user":
                additions.add(user)
            elif act == "delete_user":
                deleted.add(user)
            else:
                stats["browser"] += int(browser)
                yield Row(t, user, ip, os, t - created[user] if user in created else None)
        for user in additions:
            created[user] = t
        for user in deleted:
            created.pop(user, None)


def source(site, stats):
    if site == "iam":
        yield from iam(stats)
        return
    for i, r in enumerate(records(site)):
        stats["raw"] += 1
        if site == "commerce":
            t = seconds(r["purchase_time"])
            yield Row(
                t,
                r["user_id"],
                r["device_id"],
                r["browser"],
                t - seconds(r["signup_time"]),
                label=int(r["class"]),
            )
        elif site == "database":
            yield Row(
                seconds(r["Timestamp"]),
                r["User_ID"],
                r["Source_IP"],
                r["Role"],
                privileged={"DBA": True, "Non-DBA": False}[r["Role"]],
                label=int(r["Anomaly_Label"]),
            )
        elif site == "login":
            t = int(
                (
                    datetime.strptime(r["timestamp"], "%d-%m-%Y %H:%M") - datetime(2000, 1, 1)
                ).total_seconds()
            )
            yield Row(
                t,
                str(i),
                r["src_ip"],
                r["user_agent"],
                int(r["account_age_days"]) * 86400,
                mismatch={"1": False, "0": True}[r["device_fingerprint_match"]],
                precise=False,
                known_id=False,
                label=int(r["label"]),
            )
        else:
            raise ValueError(site)


def interactions(rows):
    seen = set()
    peers = defaultdict(set)
    for _, tied in groupby(rows, key=lambda r: r.t):
        batch = list(tied)
        for r in batch:
            people = peers[r.peer]
            other = len(people) - int(r.actor in people) if r.known_id and r.peer else None
            yield r.actor not in seen, other
        for r in batch:
            if r.known_id:
                seen.add(r.actor)
                if r.peer:
                    peers[r.peer].add(r.actor)


def wilson(tp, n):
    if n == 0:
        return None
    z = 1.96
    center = (tp + z * z / 2) / (n + z * z)
    delta = z * (tp * (n - tp) / n + z * z / 4) ** 0.5 / (n + z * z)
    return [max(0.0, center - delta), min(1.0, center + delta)]


def metrics(y, s, f):
    ok = np.isfinite(s)
    if (f & ~ok).any():
        raise ValueError("Abstention flagged")
    out = {
        "n": len(y),
        "scored": int(ok.sum()),
        "flags": int(f.sum()),
        "marked": None,
        "tp": None,
        "recall": None,
        "precision": None,
        "background_per_100k": None,
        "ap": None,
        "recall95": None,
    }
    if len(y) and (y >= 0).all():
        p = int(y.sum())
        b = len(y) - p
        h = int(y[f].sum())
        out.update(
            marked=p,
            tp=h,
            recall=h / p if p else None,
            precision=h / out["flags"] if out["flags"] else None,
            background_per_100k=(out["flags"] - h) * 100000 / b if b else None,
            recall95=wilson(h, p),
            ap=float(average_precision_score(y[ok], s[ok])) if len(np.unique(y[ok])) == 2 else None,
        )
    return out


def frequency(rows):
    chosen = [i for i, r in enumerate(rows) if r.group]
    scores = np.full(len(rows), np.nan)
    flags = np.zeros(len(rows), bool)
    series = [(rows[i].t, None, None, rows[i].group) for i in chosen]
    prior = population(series)
    scores[chosen] = prior
    ids = np.array(chosen, dtype=int)
    for span in blocks(np.array([s[0] for s in series])):
        if span.start >= 128:
            flags[ids[span]] = prior[span] > np.quantile(prior[: span.start], 0.99, method="higher")
    return scores, flags


def evaluate(site):
    stats = defaultdict(int)
    rows = sorted(source(site, stats), key=lambda r: r.t)
    if not rows or any(
        not r.actor or r.age is not None and r.age < 0 or r.label not in (0, 1, -1) for r in rows
    ):
        raise ValueError("Invalid context row")
    labels = np.array([r.label for r in rows])
    scores = stream_scores([(r.t, r.actor, r.peer) for r in rows if r.peer], *load(), False)
    first = []
    values = defaultdict(list)
    graphflags = []
    for r, (cold, other) in zip(rows, interactions(rows), strict=True):
        first.append(cold)
        g, flag, grp = scores.get((r.t, r.actor, r.peer), (0.0, False, 2))
        graphflags.append(flag)
        values["graph"].append(g if grp != 2 else np.nan)
        ident, device = contributions(
            age=r.age, privileged=r.privileged, precise=r.precise, mismatch=r.mismatch, others=other
        )
        ha = r.age is not None or r.privileged is not None
        hd = r.mismatch is not None or other is not None
        values["sharing"].append(other if other is not None else np.nan)
        values["identity"].append(sum(ident.values()) if ha else np.nan)
        values["device"].append(sum(device.values()) if hd else np.nan)
        values["context"].append(sum(ident.values()) + sum(device.values()) if ha or hd else np.nan)
        values["hybrid"].append(
            combine({**ident, **device}, flag)["points"]
            if ha or hd
            else (3 * int(flag) if grp != 2 else np.nan)
        )
    first = np.array(first)
    models = {"frequency": frequency(rows)}
    for name, v in values.items():
        s = np.array(v, dtype=float)
        models[name] = (s, np.array(graphflags) if name == "graph" else s >= 3)
    report = {}
    for name, mask in [("all", np.ones(len(rows), bool)), ("first", first)]:
        if name == "first" and not rows[0].known_id:
            continue
        details = {key: metrics(labels[mask], s[mask], f[mask]) for key, (s, f) in models.items()}
        scope = [r for r, yes in zip(rows, mask, strict=True) if yes]
        report[name] = {
            "models": details,
            "age": sum(r.age is not None for r in scope),
            "peer": sum(bool(r.peer) for r in scope),
            "group": sum(bool(r.group) for r in scope),
        }
    return {"source": dict(stats), "slices": report}


if __name__ == "__main__":
    result = {}
    for site in ["login", "database", "commerce", "iam"]:
        result[site] = evaluate(site)
        print(site, result[site]["source"], flush=True)
        for key, scope in result[site]["slices"].items():
            print(key, scope["models"]["hybrid"], flush=True)
    (ROOT / "docs/context-results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
