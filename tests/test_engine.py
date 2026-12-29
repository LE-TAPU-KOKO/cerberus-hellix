import json
from functools import partial
from pathlib import Path

import pytest

from hellix.engine import analyze as run
from hellix.ingest import parse
from hellix.trust import registry

analyze = partial(run, trust=registry(True))


def sample():
    return parse(Path("bench/demo.jsonl").read_text(encoding="utf8"))


def test_replay_retracts_confirmation_without_leaking_future():
    data = sample()
    report = analyze(data)
    case = report["cases"][0]
    assert case["verdict"] == "Impact confirmed"
    assert case["support"] == ["E-100", "E-103", "E-105"]
    reduced = analyze(data, hidden={"Audit"})
    assert all(c["verdict"] != "Impact confirmed" for c in reduced["cases"])
    assert "E-105" not in json.dumps(reduced)
    early = analyze(data, until="2026-12-09T10:42:02Z")
    assert "E-105" not in json.dumps(early)
    assert analyze(list(reversed(data))) == report


def test_unlinked_or_conflicting_observations():
    data = [e for e in sample() if e.transaction == "HX-1042"]
    effect = next(e for e in data if e.kind == "effect")
    for update in [{"trace": "other"}, {"service": "other"}, {"at": data[0].at}]:
        changed = [e if e != effect else effect.model_copy(update=update) for e in data]
        assert analyze(changed)["cases"][0]["verdict"] != "Impact confirmed"
    conflict = effect.model_copy(update={"kind": "block", "id": "B-9"})
    assert analyze(data + [conflict])["cases"][0]["verdict"] == "Inconclusive"


def test_no_network_success():
    data = [
        e
        for e in sample()
        if e.transaction == "HX-1042" and e.kind in {"request", "response", "alert"}
    ]
    assert analyze(data)["cases"][0]["verdict"] == "Attempted"
    assert analyze(data, hidden={"Network", "Detection"})["cases"] == []


def test_reject_bad_lines():
    raw = Path("bench/demo.jsonl").read_text(encoding="utf8").splitlines()[0]
    for text in [raw + "\n" + raw, raw + "\n{bad secret}", '{"transaction":"x"}', "{}", ""]:
        with pytest.raises(ValueError) as exc:
            parse(text)
        assert "secret" not in str(exc.value)


def test_all_source_masks_preserve_citation_boundaries():
    from itertools import combinations

    data = sample()
    sources = sorted({e.source for e in data})
    for size in range(len(sources) + 1):
        for mask in combinations(sources, size):
            for case in analyze(data, hidden=mask)["cases"]:
                observed = {e["id"]: e for e in case["events"]}
                assert set(case["support"]) <= observed.keys()
                assert all(e["source"] not in mask for e in observed.values())
                if case["verdict"] == "Impact confirmed":
                    assert case["id"] == "HX-1042"
                    assert set(case["support"]) == {"E-100", "E-103", "E-105"}


def test_simultaneous_and_multiple_actions_cannot_confirm():
    data = [e for e in sample() if e.transaction == "HX-1042"]
    action = next(e for e in data if e.kind == "action")
    effect = next(e for e in data if e.kind == "effect")
    assert (
        analyze([action, effect.model_copy(update={"at": action.at})])["cases"][0]["verdict"]
        != "Impact confirmed"
    )
    assert (
        analyze([action, effect, action.model_copy(update={"id": "more"})])["cases"][0]["verdict"]
        == "Inconclusive"
    )
