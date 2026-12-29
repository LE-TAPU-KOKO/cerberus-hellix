"""Self-supervised identity transfer. All identifiers stay inside the local data adapter."""

import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import numpy as np
from sklearn.metrics import average_precision_score

from hellix.behavior import HISTORY, MODELS, PAD, VOCAB, gru, observations, predict
from lab.identity_data import BASE, ROOT, TARGETS


def blocks(site):
    files = sorted((BASE / site).glob("*.bin"))
    pinned = ROOT / "docs/identity-sources.json"
    info = json.loads(pinned.read_text())[site] if pinned.exists() else None
    start = info["start"] if info else 0
    digest = hashlib.sha256()
    pending = b""
    for f in files:
        a, b = map(int, f.stem.split("-"))
        if a != start or f.stat().st_size != b - a:
            raise ValueError("Incomplete corpus " + site)
        raw = f.read_bytes()
        digest.update(raw)
        rows = (pending + raw).split(b"\n")
        pending = rows.pop()
        for row in rows:
            if row:
                yield row.rstrip(b"\r")
        start = b
    if info:
        if digest.hexdigest() != info["sha256"] or start != info["stop"]:
            raise ValueError("Corpus hash mismatch")
    elif site != "cert" or start != TARGETS[site][1]:
        raise ValueError("Run lab.identity_data before evaluation")
    if pending and start == TARGETS[site][1]:
        yield pending


def cert():
    rows = blocks("cert")
    if next(rows) != b"id,date,user,pc,activity":
        raise ValueError("Unexpected CERT header")
    for row in rows:
        _, date, user, pc, activity = row.split(b",")
        if activity == b"Logon":
            stamp = datetime.strptime(date.decode(), "%m/%d/%Y %H:%M:%S")
            yield (stamp - datetime(2010, 1, 1)) // timedelta(seconds=1), user, pc, 0


def rba(stats):
    rows = csv.DictReader(line.decode("utf8") + "\n" for line in blocks("rba"))
    for row in rows:
        stats["rows"] += 1
        if not row.get("User ID") or not row.get("IP Address"):
            stats["missing"] += 1
            continue
        stamp = datetime.fromisoformat(row["Login Timestamp"])
        second = int((stamp - datetime(2020, 1, 1)).total_seconds())
        labels = [row[k].lower() for k in ("Is Account Takeover", "Is Attack IP")]
        if not set(labels) <= {"true", "false"}:
            raise ValueError("Unexpected label")
        # Opaque local keys only. Neither the string nor its hash is a model feature.
        device = hashlib.blake2b(row["IP Address"].encode(), digest_size=16).digest()
        yield (
            second,
            int(row["User ID"]),
            device,
            int(labels[0] == "true") + 2 * int(labels[1] == "true"),
        )


def lanl(stats):
    truth_bytes = next((BASE / "truth").glob("*.bin")).read_bytes()
    if (
        hashlib.sha256(truth_bytes).hexdigest()
        != json.loads((ROOT / "docs/identity-sources.json").read_text())["truth"]["sha256"]
    ):
        raise ValueError("Annotation hash mismatch")
    truth = gzip.decompress(truth_bytes)
    marked = {
        tuple(line.split(b","))
        for line in truth.splitlines()
        if 691200 <= int(line.split(b",")[0]) < 777600
    }
    stats["source_annotations"] = len(marked)
    matched = set()
    user = re.compile(rb"U[0-9]+@[^,]+")
    lines = blocks("lanl")
    next(lines)  # partial row before the interval
    for line in lines:
        stamp, actor, _, source, destination, _ = line.split(b",", 5)
        t = int(stamp)
        if not 691200 <= t < 777600:
            continue
        stats["rows"] += 1
        if not user.fullmatch(actor):
            stats["outside_scope"] += 1
            continue
        edge = (stamp, actor, source, destination)
        label = edge in marked
        if label:
            matched.add(edge)
        yield t, actor, source, int(label)
    stats["matched_annotations"] = len(matched)


def fit():
    import torch

    torch.manual_seed(17)
    torch.set_num_threads(3)
    torch.use_deterministic_algorithms(True)
    data = sorted(cert())
    cut = data[len(data) * 4 // 5][0]
    train = bytearray()
    cal = bytearray()
    for t, _, key, _ in observations(data):
        (train if t < cut else cal).extend(key)
    del data
    train = np.frombuffer(train, dtype="uint8").reshape(-1, HISTORY + 1)
    cal = np.frombuffer(cal, dtype="uint8").reshape(-1, HISTORY + 1)
    print("fit,calibration", len(train), len(cal), flush=True)
    counts = np.ones((PAD + 1, VOCAB))
    np.add.at(counts, (train[:, -2], train[:, -1]), 1)
    totals = counts.sum(axis=0)
    embedding = torch.nn.Embedding(PAD + 1, 12)
    layer = torch.nn.GRU(12, 24, batch_first=True)
    head = torch.nn.Linear(24, VOCAB)
    model = torch.nn.ModuleList([embedding, layer, head])
    optim = torch.optim.AdamW(model.parameters(), lr=0.008)

    def forward(x):
        return head(layer(embedding(x))[1][-1])

    batch = torch.tensor(train, dtype=torch.long)
    losses = []
    for epoch in range(5):
        loss_sum = 0.0
        for subset in torch.randperm(len(batch)).split(1024):
            rows = batch[subset]
            logits = forward(rows[:, :-1])
            loss = torch.nn.functional.cross_entropy(logits, rows[:, -1])
            optim.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optim.step()
            loss_sum += loss.item() * len(rows)
        losses.append(loss_sum / len(batch))
        print("epoch", epoch + 1, losses[-1], flush=True)
    weights = {
        "transition": -np.log(counts / counts.sum(axis=1, keepdims=True)),
        "frequency": -np.log(totals / totals.sum()),
        "embedding": embedding.weight.detach().numpy(),
        "head": head.weight.detach().numpy(),
        "offset": head.bias.detach().numpy(),
        **{k: v.numpy() for k, v in layer.state_dict().items()},
    }
    test = cal[:2048, :-1]
    error = float(
        np.abs(
            gru(test, weights) - forward(torch.tensor(test, dtype=torch.long)).detach().numpy()
        ).max()
    )
    if error > 1e-4:
        raise ValueError("Failed runtime parity")
    limits = {
        k: float(np.quantile(v, 0.99, method="higher")) for k, v in predict(cal, weights).items()
    }
    MODELS.mkdir(exist_ok=True, parents=True)
    path = MODELS / "weights.npz"
    np.savez(path, **weights)
    card = {
        "version": "identity-v1",
        "history": HISTORY,
        "train": len(train),
        "calibration": len(cal),
        "loss": losses,
        "limits": limits,
        "max_logit_error": error,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    (MODELS / "card.json").write_text(json.dumps(card, indent=2))
    print(card, flush=True)
    return weights, card


def metrics(y, w, score, limit):
    flagged = score > limit
    pos = int(w @ y)
    neg = int(w.sum()) - pos
    tp = int(w @ (flagged * y))
    fp = int(w @ flagged) - tp
    return {
        "marked": pos,
        "rows": pos + neg,
        "flagged": tp + fp,
        "tp": tp,
        "background_flags": fp,
        "prevalence": pos / (pos + neg) if pos + neg else None,
        "recall": tp / pos if pos else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "per_100k": fp * 100000 / neg if neg else None,
        "ap": float(average_precision_score(y, score, sample_weight=w)) if pos and neg else None,
    }


def evaluate(site, source, weights, card):
    stats = Counter()
    counts = Counter()
    # First marked observation and first flagged marked observation per account.
    marked = defaultdict(list)
    for t, actor, row, bits in observations(source(stats)):
        counts[row, bits] += 1
        if bits & 1:
            marked[actor].append((t, row))
    print(site, stats, len(counts), flush=True)
    keys = list(dict.fromkeys(row for row, bits in counts))
    matrix = np.frombuffer(b"".join(keys), dtype=np.uint8).reshape(-1, HISTORY + 1)
    preds = predict(matrix, weights)
    idx = {k: i for i, k in enumerate(keys)}
    offsets = np.array([idx[r] for r, b in counts])
    labels = np.array([b for r, b in counts])
    w = np.array(list(counts.values()))
    warm = matrix[offsets, -1] >= 2
    report = {
        "source": dict(stats),
        "accounts_with_primary_mark": len(marked),
        "observations": int(w.sum()),
        "cold": int(w[~warm].sum()),
        "primary": {},
    }
    for name, score in preds.items():
        limit = card["limits"][name]
        delays = []
        for hits in marked.values():
            first = next((t for t, k in hits if score[idx[k]] > limit), None)
            if first is not None:
                delays.append(first - hits[0][0])
        result = {
            "marked_accounts_detected": len(delays),
            "median_delay_seconds": float(np.median(delays)) if delays else None,
        }
        for split, m in [("all", np.ones(len(labels), bool)), ("warm", warm), ("cold", ~warm)]:
            result[split] = metrics(labels[m] & 1, w[m], score[offsets[m]], limit)
        report["primary"][name] = result
        if site == "rba":
            report.setdefault("ip_reputation_proxy", {})[name] = metrics(
                labels >> 1, w, score[offsets], limit
            )
    print(site, report["primary"]["gru"]["all"], flush=True)
    return report


def study():
    weights, card = fit()
    results = {
        site: evaluate(site, source, weights, card)
        for site, source in [("lanl", lanl), ("rba", rba)]
    }
    eligible = [
        name
        for name in card["limits"]
        if all(
            (site["primary"][name]["all"]["recall"] or 0) >= 0.8
            and site["primary"][name]["all"]["per_100k"] <= 1000
            for site in results.values()
        )
    ]
    return {"training": card, "external": results, "eligible": eligible}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-only", action="store_true")
    args = parser.parse_args()
    if args.fit_only:
        fit()
    else:
        (ROOT / "docs/behavior-results.json").write_text(
            json.dumps(study(), indent=2) + "\n", encoding="utf8"
        )
