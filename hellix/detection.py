"""Offline, advisory path scoring. This module has no dependency on outcome rules."""

import hashlib
import json
import math
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / ".hellix" / "models" / "path-v1"
WIDTH = 192
CONTRACT = "path-v1"


def normalize(url):
    try:
        # Preserve origin-form paths, including leading repeated slashes.
        value = urlsplit(url).path if url.lower().startswith(("http://", "https://")) else url
    except ValueError:
        return ""
    value = value.split("?", 1)[0].split("#", 1)[0][:240]
    value = unicodedata.normalize("NFKC", unquote(value)).casefold().strip()
    return value.encode("utf-8")[:WIDTH].decode("utf-8", "ignore") if value.startswith("/") else ""


def features(paths):
    tokens = np.zeros((len(paths), WIDTH), dtype=np.int64)
    stats = []
    for i, path in enumerate(paths):
        raw = path.encode("utf-8")
        tokens[i, : len(raw)] = np.frombuffer(raw, dtype=np.uint8).astype(np.int64) + 1
        n = max(len(path), 1)
        counts = Counter(path)
        entropy = -sum(v / n * math.log2(v / n) for v in counts.values())
        stats.append(
            [
                n,
                len(counts),
                entropy,
                max(map(len, path.split("/"))),
                sum(c.isdigit() for c in path) / n,
                sum(c.isalpha() for c in path) / n,
                sum(ord(c) > 127 for c in path) / n,
                *[counts[c] for c in "/._-:%=+~;"],
            ]
        )
    return tokens, np.asarray(stats, dtype=np.float32)


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def session(path):
    import onnxruntime as ort

    config = ort.SessionOptions()
    config.intra_op_num_threads = 2
    config.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), config, providers=["CPUExecutionProvider"])


class Ensemble:
    def __init__(self, folder):
        from lightgbm import Booster

        self.card = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
        if self.card["contract"] != CONTRACT:
            raise ValueError("Feature mismatch")
        for name in ("text.onnx", "trees.txt"):
            if (
                hashlib.sha256((folder / name).read_bytes()).hexdigest()
                != self.card["artifacts"][name]
            ):
                raise ValueError("Detector checksum mismatch")
        self.cnn = session(folder / "text.onnx")
        self.trees = Booster(model_file=str(folder / "trees.txt"))

    def predict(self, paths):
        for start in range(0, len(paths), 128):
            tokens, x = features(paths[start : start + 128])
            cnn = self.cnn.run(None, {"path": tokens})[0].reshape(-1)
            trees = self.trees.predict(x, raw_score=True, num_threads=2)
            a, b, offset = self.card["stack"]
            fusion = sigmoid(a * cnn + b * trees + offset)
            if not np.isfinite(fusion).all():
                raise ValueError("Invalid score")
            for c, t, f in zip(sigmoid(cnn), sigmoid(trees), fusion, strict=True):
                yield {
                    "cnn": float(c),
                    "trees": float(t),
                    "score": float(f),
                    "review": bool(f >= self.card["threshold"]),
                    "disagree": bool((c >= 0.5) != (t >= 0.5)),
                }


@lru_cache(maxsize=1)
def load():
    if not (BUNDLE / "manifest.json").is_file():
        return None
    return Ensemble(BUNDLE)


def score_requests(events):
    inputs = {}
    for e in events:
        if e.kind != "request":
            continue
        path = normalize(e.detail.partition(" ")[2])
        if len(path) > 1:
            inputs[e.id] = path
    try:
        model = load()
        if model is None:
            return {}, {"state": "unavailable"}
        unique = list(dict.fromkeys(inputs.values()))
        scores = dict(zip(unique, model.predict(unique), strict=True))
        return {k: {"id": k, **scores[path]} for k, path in inputs.items()}, {
            "state": "ready",
            "version": model.card["version"],
            "threshold": model.card["threshold"],
            "scored": len(inputs),
            "review": sum(scores[v]["review"] for v in inputs.values()),
        }
    except Exception:  # noqa: BLE001 - isolate native runtime errors from the verifier
        # The deterministic verifier stays available if native ML libraries or files fail.
        return {}, {"state": "error"}
