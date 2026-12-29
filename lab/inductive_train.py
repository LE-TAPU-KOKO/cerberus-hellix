"""Fit inductive temporal message passing and an endpoint-history ablation."""

import hashlib
import json
from collections import Counter

import numpy as np
import torch
from torch import nn

from hellix.inductive import BASE, VOCAB, WIDTH, encode, limits, represent, run
from lab.behavior import cert, lanl, rba


class TemporalNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.message = nn.Linear(WIDTH, 24)
        self.attention = nn.Linear(24, 1, bias=False)
        self.decay = nn.Parameter(torch.tensor(1.0))
        self.update = nn.Linear(48, 24)
        self.out = nn.Linear(24, VOCAB)

    def forward(self, x):
        valid = x[..., 0] > 0
        h = torch.tanh(self.message(x))
        lg = self.attention(h).squeeze(-1) - nn.functional.softplus(self.decay) * x[..., 1]
        alpha = torch.softmax(lg.masked_fill(~valid, -1e6), dim=-1) * valid
        neighbors = torch.sum(h * alpha.unsqueeze(-1), dim=-2)
        node = torch.tanh(self.update(torch.cat([neighbors, h[:, :, 0]], dim=-1)))
        return self.out(node)


def prefix(rows):
    data = []
    for t, a, b, _ in rows:
        if len(data) >= 60000 and data[-1][0] != t:
            break
        data.append((t, a, b, 0))
    return data


def domains():
    sources = {
        "cert": prefix(sorted(cert())),
        "lanl": prefix(lanl(Counter())),
        "rba": prefix(rba(Counter())),
    }
    result = {}
    for name, edges in sources.items():
        split = edges[len(edges) * 4 // 5][0]
        x, y, t, _ = encode(edges)
        i = int(np.searchsorted(t, split))
        result[name] = (x[:i], y[:i], x[i:], y[i:], t[i:])
        print(name, i, len(x) - i, flush=True)
    return result


def fit(sources, neighbors):
    torch.manual_seed(215)
    x = torch.from_numpy(np.concatenate([v[0] for v in sources.values()]))
    y = torch.from_numpy(np.concatenate([v[1] for v in sources.values()]))
    if not neighbors:
        x[..., 6:] = 0
    model = TemporalNet()
    opt = torch.optim.AdamW(model.parameters(), lr=0.006)
    history = []
    for epoch in range(6):
        total = n = 0
        for subset in torch.randperm(len(x)).split(1024):
            rows = x[subset]
            mask = rows[:, :, 0, 0] > 0
            if not mask.any():
                continue
            logits = model(rows)[mask]
            loss = nn.functional.cross_entropy(logits, y[subset][mask])
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total += float(loss.item()) * len(logits)
            n += len(logits)
        history.append(total / n)
    weights = {k: v.numpy() for k, v in model.state_dict().items()}
    test = x[:2048]
    with torch.no_grad():
        reference = model(test).numpy()
    observed = represent(test.numpy(), weights) @ weights["out.weight"].T + weights["out.bias"]
    error = float(np.abs(observed - reference).max())
    if error > 1e-4:
        raise ValueError("Runtime parity failed")
    ceilings = [0.0, 0.0]
    sites = {}
    for name, (train, _, val, target, times) in sources.items():
        sample = val.copy()
        if not neighbors:
            sample[..., 6:] = 0
        scores, _, group, _, _ = run(sample, target, times, weights, [0.0, 0.0])
        thresholds = limits(scores, group)
        for i, limit in enumerate(thresholds):
            if limit is not None:
                ceilings[i] = max(ceilings[i], limit)
        sites[name] = {
            "train": len(train),
            "calibration": len(val),
            "limits": thresholds,
            "eligible": int((group < 2).sum()),
            "nll": float(scores[group < 2].mean()),
        }
    path = BASE / ("graph.npz" if neighbors else "history.npz")
    np.savez(path, **weights)
    card = {
        "training_loss": history,
        "max_error": error,
        "thresholds": ceilings,
        "sources": sites,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    print(path.name, history, ceilings, error, flush=True)
    return card


def train():
    torch.set_num_threads(3)
    torch.use_deterministic_algorithms(True)
    BASE.mkdir(parents=True, exist_ok=True)
    sources = domains()
    graph = fit(sources, True)
    card = {**graph, "history_only": fit(sources, False)}
    (BASE / "card.json").write_text(json.dumps(card, indent=2))
    np.savez_compressed(
        BASE / "retention.npz",
        x=np.concatenate([v[2][:2048] for v in sources.values()]),
        y=np.concatenate([v[3][:2048] for v in sources.values()]),
    )


if __name__ == "__main__":
    train()
