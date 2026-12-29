"""Replay a local label session from a bounded JSON transcript."""

import argparse
import json
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import Field

from .flow_audit import Answers, Flow, read
from .ingest import unique
from .rare import Screen, encoder, split
from .schema import Fingerprint, IntentData
from .transparency import digest


class ActivePopulation(IntentData):
    pilot: Literal[8, 16, 32]
    rows: tuple[Flow, ...] = Field(min_length=65, max_length=4096)


class Session(IntentData):
    population: ActivePopulation
    mode: Literal["active", "fixed", "raw", "random"] = "active"
    seed: Fingerprint | None = None
    rounds: tuple[Answers, ...] = Field(default=(), max_length=8)
    audit_seed: Fingerprint | None = None
    audit: Answers | None = None


def validate(reply, assignment, requested):
    if reply.assignment != assignment or set(reply.labels) != set(requested):
        raise ValueError("Answers must match this assignment exactly")
    return [reply.labels[k] for k in requested]


def run(session: Session):
    data = session.population
    ids = [r.id for r in data.rows]
    X = np.array([[round(r.ms, 3), r.sent, r.received, r.packets] for r in data.rows])
    if len(set(ids)) != len(X) or len(set(map(tuple, X))) != len(X):
        raise ValueError("Repeated flow or identifier")
    seed = session.seed
    audit_seed = session.audit_seed
    trained = len(session.rounds) * 4
    if trained > data.pilot or (trained and not seed) or (session.audit and not audit_seed):
        raise ValueError("Invalid session history")
    if audit_seed and (trained != data.pilot or audit_seed == seed):
        raise ValueError("Audit requires finished pilot and fresh seed")
    model = encoder()[0]
    root = digest(["hellix/active/v1", data.model_dump(mode="json"), session.mode, model])
    receipt = {
        "population": root,
        "model": model,
        "mode": session.mode,
        "size": len(ids),
        "budget": data.pilot,
        "trained": trained,
    }
    if not seed:
        return {**receipt, "stage": "lock population"}
    pool, test = split(len(X), seed)
    screen = Screen.build(X, pool, test, session.mode)
    answers = {}
    chain = digest([root, seed])
    receipt.update(pool=len(pool), held=len(test))
    for j in range(data.pilot // 4):
        indices = screen.query(seed, answers)
        requested = [ids[i] for i in indices]
        task = digest(["query", chain, requested])
        if j == len(session.rounds):
            reasons = (
                ["random"] * 4
                if not j or session.mode == "random"
                else ["relevance", "uncertainty", "isolation", "coverage"]
            )
            return {
                **receipt,
                "stage": "query",
                "hits": sum(answers.values()),
                "requested": requested,
                "reasons": reasons,
                "assignment": task,
            }
        outcomes = validate(session.rounds[j], task, requested)
        chain = digest([task, outcomes])
        answers.update(zip(indices, outcomes, strict=True))
    scores = screen.score(answers)
    frame = scores.frame
    cohort = digest(["cohort", chain, scores.pairs])
    ranked = np.argsort(-scores.rank, kind="stable")[:20]
    receipt.update(
        cohort=cohort,
        candidates=len(frame.candidates),
        hits=sum(answers.values()),
        hypotheses=[
            {"id": ids[test[i]], "score": round(float(scores.rank[i]), 6), "views": scores.pairs[i]}
            for i in ranked
        ],
    )
    if not audit_seed:
        return {**receipt, "stage": "lock candidates"}
    chosen = frame.draw(32, audit_seed)
    requested = [ids[test[i]] for i in chosen.targeted]
    task = digest(["audit", cohort, audit_seed, requested])
    if session.audit is None:
        return {**receipt, "stage": "audit", "requested": requested, "assignment": task}
    labels = dict(zip(chosen.targeted, validate(session.audit, task, requested), strict=True))
    assessment = frame.assess(32, audit_seed, labels)
    reviews = [ids[test[i]] for i in frame.candidates if assessment["release"] and i not in labels]
    return {
        **receipt,
        "stage": "advisory only",
        "assessment": assessment,
        "review": reviews,
        "labels_used": len(labels) + trained,
        "deferred": len(test) - len(labels) - len(reviews),
    }


def process(body):
    return run(Session.model_validate(json.loads(body, object_pairs_hook=unique)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript", type=Path)
    args = parser.parse_args()
    try:
        result = run(read(args.transcript, Session))
    except (ValueError, OSError, RecursionError):
        parser.error("Invalid input, assignment or unreadable transcript")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
