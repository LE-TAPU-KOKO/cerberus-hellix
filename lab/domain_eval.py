"""Fit first, freeze the development card, then separately open the test sites."""

import argparse
import csv
import io
import json
import zipfile
from datetime import datetime

import numpy as np

from hellix.domain import FEATURES, MODEL, encode, intervene, predict
from lab.cold_context import data
from lab.context_eval import metrics
from lab.domain_data import SOURCES, raw
from lab.inductive_eval import DATA, FILES, PINS, checksum
from lab.select_logins import public_rows

DEV = ("enterprise", "sessions", "anom", "finn", "brady")
MODELS = ("rarity", "erm", "dro", "paired", "joint")
SEEDS = (17, 29, 43)


def sec(t):
    return int((t - datetime(2000, 1, 1)).total_seconds())


def stream(site):
    if site == "enterprise":
        path = DATA / "enterprise.zip"
        if checksum(path) != json.loads(PINS.read_text())[path.name]["sha256"]:
            raise ValueError("Input changed")
        with zipfile.ZipFile(path) as archive, archive.open(FILES[site]) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                yield (
                    sec(datetime.fromisoformat(r["timestamp"])),
                    r["user_id"],
                    r["src_subnet"],
                    r["src_host"],
                    {"True": 1, "False": 0}[r["is_malicious"]],
                )
    elif site == "sessions":
        for t, user, peer, _, label in data(site):
            yield t, user, peer[-1], peer[:-1], label
    elif site in DEV:
        label = {"anom": "is_anomalous", "finn": "is_suspicious", "brady": "is_anomaly"}[site]
        for stamp, user, place, r in public_rows(site):
            yield sec(stamp), user, place, r.get("device"), int(float(r[label]))
    else:
        for r in raw(site):
            if site == "risk" and r["action"] != "login":
                continue
            t = sec(datetime.fromisoformat(r.get("ts") or r.get("login_ts") or r["timestamp"]))
            yield (
                t,
                r.get("user") or r["user_id"],
                r["city"],
                r["device_id" if site == "ato" else "device"],
                int(r["is_account_takeover" if site == "ato" else "is_attack"]),
            )


def matrix(site):
    rows = sorted(stream(site), key=lambda r: r[0])
    x = np.asarray(list(encode(r[:4] for r in rows)), dtype=np.float32)
    y = np.array([r[-1] for r in rows])
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Expected binary truth")
    t = np.array([r[0] for r in rows])
    return x, y, int(t.searchsorted(t[len(t) * 4 // 5]))


def train(dev, method, seed):
    import torch
    from torch import nn

    torch.set_num_threads(1)
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    groups = [x[:k][y[:k] == c] for x, y, k in dev.values() for c in (0, 1)]
    model = nn.Sequential(nn.Linear(len(FEATURES), 16), nn.Tanh(), nn.Linear(16, 1))
    opt = torch.optim.AdamW(model.parameters(), lr=0.006, weight_decay=0.01)
    target = torch.arange(2).repeat_interleave(48).repeat(len(dev)).float()
    q = torch.zeros(len(dev))
    for _ in range(400):
        a = np.vstack([g[rng.integers(len(g), size=48)] for g in groups])
        x = torch.from_numpy(a)
        h = model[:2](x)

        def loss(rep):
            return nn.functional.binary_cross_entropy_with_logits(
                model[2](rep).flatten(), target, reduction="none"
            )

        risk = loss(h)
        if method in ("paired", "joint"):
            twin = model[:2](torch.from_numpy(intervene(a, 8, True)))
            risk = (risk + loss(twin)) / 2 + 5 * (h - twin).square().mean(1)
        by_site = risk.view(len(dev), -1).mean(1)
        if method in ("dro", "joint"):
            q += 0.08 * by_site.detach()
        obj = by_site @ q.softmax(0)
        opt.zero_grad()
        obj.backward()
        opt.step()
    weights = [p.detach().tolist() for p in model.parameters()]
    score, _ = predict({"features": list(FEATURES), "weights": [weights], "cutoff": 1}, a)
    np.testing.assert_allclose(score, model(x).sigmoid().detach().flatten().numpy(), atol=1e-6)
    return weights, q.softmax(0).tolist()


def fit():
    dev = {}
    for s in DEV:
        x, y, k = matrix(s)
        print(s, len(y), k, y[:k].sum(), flush=True)
        dev[s] = (x, y, k)
    trainable = {s: v for s, v in dev.items() if len(np.unique(v[1][: v[2]])) == 2}
    cards = {}
    for name in MODELS:
        card = {
            "features": list(FEATURES),
            "cutoff": 1,
            "weights": [],
            "site_weights": [],
            "sources": list(trainable),
        }
        if name != "rarity":
            for seed in SEEDS:
                weights, q = train(trainable, name, seed)
                card["weights"].append(weights)
                card["site_weights"].append(q)
        card["background99"] = {
            s: float(np.quantile(predict(card, x[k:][y[k:] == 0])[0], 0.99, method="higher"))
            for s, (x, y, k) in dev.items()
        }
        card["cutoff"] = max(card["background99"].values())
        cards[name] = card
        print(name, card["cutoff"], flush=True)
    MODEL.write_text(json.dumps(cards, allow_nan=False) + "\n")


def evaluate(cards, x, y):
    out = {}
    for name, card in cards.items():
        scores, h = predict(card, x)
        flags = scores > card["cutoff"]
        cohorts = {"first": x[:, 0] == 1, "all": np.ones(len(y), dtype=bool)}
        result = {
            key: {**metrics(y[m], scores[m], flags[m]), "changes": {}} for key, m in cohorts.items()
        }
        for label, shift, hide in [("clock", -5, False), ("device", 0, True), ("both", -5, True)]:
            other, z = predict(card, intervene(x, shift, hide))
            delta = np.abs(other - scores)
            flip = (other > card["cutoff"]) != flags
            move = np.mean((h - z) ** 2, axis=1)
            for key, m in cohorts.items():
                result[key]["changes"][label] = {
                    "delta": float(delta[m].mean()),
                    "flips": int(flip[m].sum()),
                    "latent_rms": float(np.sqrt(move[m].mean())),
                }
        out[name] = result
    return out


def test_sites():
    cards = json.loads(MODEL.read_text())
    results = {"model_sha256": checksum(MODEL), "sites": {}}
    for s in SOURCES:
        x, y, _ = matrix(s)
        res = evaluate(cards, x, y)
        results["sites"][s] = res
        print(s, res["joint"]["first"], flush=True)
    MODEL.with_name("domain-results.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fit", "test"])
    args = parser.parse_args()
    fit() if args.stage == "fit" else test_sites()
