"""Local mechanism tests with synthetic identities and ephemeral collector keys."""

import base64
import json
from datetime import UTC, datetime, timedelta
from random import Random

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sklearn.linear_model import LogisticRegression

from hellix.collector import attest, sign_context
from hellix.schema import DeviceAssertion, DirectoryAssertion, Event
from hellix.trust import Registry
from lab.context_data import ROOT
from lab.signed_replay import evaluate, feature, replay

# Each environment sets normal mismatch, unmanaged and weak factor probabilities.
SITES = {
    "office": (0.02, 0.05, 0.09),
    "remote": (0.12, 0.52, 0.20),
    "shared": (0.10, 0.02, 0.04),
    "enrolled": (0.02, 0.05, 0.09),
}


def simulate(site, n, seed, *, rates=None, pool=None, native=False):
    random = Random(seed)
    mismatch, unmanaged, weak = rates or SITES[site]
    keys = {name: Ed25519PrivateKey.generate() for name in ("Directory", "Device", "Authorization")}
    if native:
        keys["Verification"] = Ed25519PrivateKey.generate()
    trust = Registry(
        {
            k: {
                "domain": k,
                "source": k,
                "service": site,
                "public_key": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
            }
            for k, key in keys.items()
        }
    )
    records = []
    truth = {}
    for i in range(n):
        incident = random.random() < 0.08
        exposed = incident and site != "enrolled"
        now = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=30 * i)
        origin = f"endpoint-{i}"
        if (site == "shared" or pool is not None) and random.random() < (
            0.65 if pool is None else pool
        ):
            origin = f"pool-{random.randrange(75)}"
        elif exposed and random.random() < 0.4:
            origin = f"pool-{random.randrange(35)}"
        request = Event(
            id=f"L-{i}",
            at=now,
            transaction=f"tx-{i}",
            service=site,
            kind="allow",
            detail="Synthetic login",
            principal=f"actor-{i}",
            origin=origin,
            operation="login",
            trace=f"request-{i}",
        )
        period = {
            "observed": now - timedelta(seconds=8),
            "issued": now - timedelta(seconds=3),
            "expires": now + timedelta(seconds=40),
        }
        young = random.random() < (0.29 if exposed else 0.08)
        identity = DirectoryAssertion(
            issuer="Directory",
            created=now - timedelta(hours=8 if young else 500),
            privileged=random.random() < 0.1,
            factor="weak" if random.random() < (0.6 if exposed else weak) else "strong",
            **period,
        )
        if random.random() < 0.04:
            period["observed"] = now - timedelta(minutes=10)
        device = DeviceAssertion(
            issuer="Device",
            binding="mismatch" if random.random() < (0.78 if exposed else mismatch) else "match",
            managed=random.random() >= (0.65 if exposed else unmanaged),
            compliant=random.random() >= (0.45 if exposed else 0.03),
            **period,
        )
        signed = request.model_copy(
            update={
                "directory": sign_context(request, identity, keys["Directory"].sign),
                "device": sign_context(request, device, keys["Device"].sign)
                if random.random() > 0.04
                else None,
            }
        )
        records.append(attest(signed, "Authorization", keys["Authorization"].sign))
        truth[request.id] = int(incident)
    if native:
        return records, trust, keys, truth
    return list(replay(records, trust)), truth


def train():
    data, y = simulate("office", 4000, 310)

    def matrix(scope):
        kept = [(feature(row, g), y[k]) for k, row, g in scope if row["state"] == "verified"]
        return np.array([x for x, _ in kept]), np.array([label for _, label in kept])

    train_x, train_y = matrix(data[:3000])
    val_x, val_y = matrix(data[3000:])
    clf = LogisticRegression(max_iter=500).fit(train_x, train_y)
    threshold = np.quantile(clf.decision_function(val_x[val_y == 0]), 0.99, method="higher")
    return {
        "weights": clf.coef_[0].tolist(),
        "bias": float(clf.intercept_[0]),
        "cutoff": float(threshold),
        "train_eligible": len(train_y),
        "calibration_background": int((val_y == 0).sum()),
    }


if __name__ == "__main__":
    model = train()
    output = {"model": model, "synthetic": {}}
    for i, site in enumerate(("remote", "shared", "enrolled")):
        batch, labels = simulate(site, 2000, 420 + i)
        report = evaluate(batch, labels, model)
        output["synthetic"][site] = report
        print(site, report["first"], flush=True)
    (ROOT / "docs/signed-stress.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
