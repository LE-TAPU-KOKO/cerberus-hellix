"""Retrospective pilot and outcome sampling for local, de-identified flow tables."""

import argparse
import json
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, StrictBool
from scipy.spatial.distance import cdist

from .ingest import unique
from .limited import Frame, sample
from .schema import Fingerprint, Identity, IntentData
from .transparency import digest


def views(X):
    t, a, b, p = X.T
    for features in (X, np.column_stack((t, a + b, (a + b) / np.maximum(p, 1), p))):
        z = np.log1p(features)
        yield (z - z.mean(axis=0)) / np.maximum(z.std(axis=0), 1e-8)


def predict(features, pilot, targets, examples):
    scores = []
    for X, metric in zip(features, ("euclidean", "cityblock"), strict=True):
        d = cdist(X[targets], X[pilot], metric=metric)
        indices = d.argsort(kind="stable")[:, :3]
        weights = 1 / np.maximum(np.take_along_axis(d, indices, axis=1), 1e-8)
        prob = (weights * examples[indices]).sum(axis=1) / weights.sum(axis=1)
        scores.append([int(100 * max(v, 1 - v)) * (1 if v >= 0.5 else -1) for v in prob])
    return list(zip(*scores, strict=True))


Measure = Annotated[float, Field(strict=True, ge=0, le=1e15, allow_inf_nan=False)]


class Flow(IntentData):
    id: Identity
    ms: Measure
    sent: Measure
    received: Measure
    packets: Annotated[int, Field(strict=True, ge=0, le=10**12)]


class Population(IntentData):
    pilot: Literal[16, 32]
    rows: tuple[Flow, ...] = Field(min_length=65, max_length=4096)


class Answers(IntentData):
    assignment: Fingerprint
    labels: dict[Identity, StrictBool]


def run(data, pilot_seed=None, training=None, audit_seed=None, audit=None):
    ids = [x.id for x in data.rows]
    X = np.array([[r.ms, r.sent, r.received, r.packets] for r in data.rows], dtype=float)
    if len(set(ids)) != len(ids) or len(set(map(tuple, X))) != len(ids):
        raise ValueError("Expected distinct IDs and flow measurements")
    root = digest(["hellix/flows/v1", data.model_dump(mode="json")])
    receipt = {"population": root, "size": len(ids), "pilot": data.pilot}
    if pilot_seed is None:
        if any(v is not None for v in (training, audit_seed, audit)):
            raise ValueError("Missing pilot seed")
        return {**receipt, "stage": "lock population"}
    from pydantic import TypeAdapter

    check = TypeAdapter(Fingerprint)
    check.validate_python(pilot_seed)
    pilot = list(sample(range(len(ids)), data.pilot, pilot_seed))
    selected = [ids[i] for i in pilot]
    task = digest(["hellix/flows/pilot/v1", root, pilot_seed, selected])
    receipt.update(pilot_assignment=task)
    if training is None:
        if audit_seed is not None or audit is not None:
            raise ValueError("Missing pilot outcomes")
        return {**receipt, "stage": "pilot", "assignment": task, "requested": selected}
    if training.assignment != task or set(training.labels) != set(selected):
        raise ValueError("Pilot answers do not match this draw")
    targets = np.delete(np.arange(len(ids)), sorted(pilot))
    pairs = predict(
        tuple(views(X)), pilot, targets, np.array([training.labels[k] for k in selected])
    )
    cohort = digest(
        ["hellix/flows/predictions/v1", task, [training.labels[k] for k in selected], pairs]
    )
    frame = Frame.freeze(pairs)
    receipt.update(cohort=cohort, candidates=len(frame.candidates))
    if audit_seed is None:
        if audit is not None:
            raise ValueError("Missing audit seed")
        return {**receipt, "stage": "lock candidates"}
    if check.validate_python(audit_seed) == pilot_seed:
        raise ValueError("Expected a separate audit draw")
    chosen = frame.draw(32, audit_seed)
    requested = [ids[targets[i]] for i in chosen.targeted]
    assignment = digest(["hellix/flows/audit/v1", cohort, audit_seed, requested])
    receipt.update(assignment=assignment)
    if audit is None:
        return {**receipt, "stage": "audit", "requested": requested}
    if audit.assignment != assignment or set(audit.labels) != set(requested):
        raise ValueError("Audit answers do not match this draw")
    labels = {i: audit.labels[ids[targets[i]]] for i in chosen.targeted}
    report = frame.assess(32, audit_seed, labels)
    reviews = [ids[targets[i]] for i in frame.candidates if i not in labels and report["release"]]
    return {
        **receipt,
        "stage": "advisory only",
        "assessment": report,
        "review": reviews,
        "deferred": len(targets) - len(labels) - len(reviews),
        "labels_used": len(labels) + len(pilot),
    }


def read(path, cls):
    if path.stat().st_size > 4000000:
        raise ValueError("Oversized flow input")
    return cls.model_validate(json.loads(path.read_bytes(), object_pairs_hook=unique))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("population", type=Path)
    parser.add_argument("--pilot-seed")
    parser.add_argument("--training", type=Path)
    parser.add_argument("--audit-seed")
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args()
    try:
        result = run(
            read(args.population, Population),
            args.pilot_seed,
            read(args.training, Answers) if args.training else None,
            args.audit_seed,
            read(args.audit, Answers) if args.audit else None,
        )
    except (OSError, ValueError) as e:
        parser.error(str(e))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
