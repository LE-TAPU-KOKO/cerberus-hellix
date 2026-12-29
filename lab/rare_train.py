"""Fit a small encoder with no outcomes, including for model selection."""

import json
from hashlib import sha256

import numpy as np
import torch
from torch import nn

from hellix.rare import MODEL_HASH, align, measures
from lab.rare_data import CACHE, ROOT, digest


def fit(raw):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(20)
    source = measures(raw.reshape(-1, 4))
    mean = source.mean(axis=0)
    std = np.maximum(source.std(axis=0), 0.1)
    features = np.concatenate([align(X, X, mean, std, True)[:, :4] for X in raw])
    train = torch.tensor(features, dtype=torch.float32)
    encoder = nn.Sequential(nn.Linear(4, 32), nn.Tanh(), nn.Linear(32, 8), nn.Tanh())
    network = nn.Sequential(encoder, nn.Linear(8, 32), nn.Tanh(), nn.Linear(32, 4))
    optimizer = torch.optim.AdamW(network.parameters(), lr=0.003)
    losses = []
    for _ in range(40):
        total = 0
        for idx in torch.randperm(len(train)).split(256):
            x = train[idx]
            missing = torch.rand_like(x) < 0.25
            corrupted = torch.where(missing, 0.0, x + 0.08 * torch.randn_like(x))
            residual = (network(corrupted) - x).square()
            loss = (residual * (1 + missing.float())).mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total += loss.item() * len(idx)
        losses.append(round(total / len(train), 6))
    params = [p.detach().numpy().astype(float).tolist() for p in encoder.parameters()]
    return {
        "version": 1,
        "rows": len(train),
        "mean": mean.tolist(),
        "std": std.tolist(),
        "weights": params,
        "loss": losses,
    }


def main():
    raw = CACHE / "development.npy"
    if digest(raw) != json.loads((ROOT / "docs/rare-inputs.json").read_text())["development"]:
        raise ValueError("Development matrix changed")
    model = fit(np.load(raw, allow_pickle=False))
    model["training_hash"] = digest(raw)
    path = ROOT / "bench/rare-encoder.json"
    serialized = (json.dumps(model, separators=(",", ":")) + "\n").encode()
    if sha256(serialized).hexdigest() != MODEL_HASH:
        raise ValueError("Retraining differs from pinned weights. Preserved original model.")
    path.write_bytes(serialized)
    print(digest(path), model["loss"][0], model["loss"][-1])


if __name__ == "__main__":
    main()
