import json
from pathlib import Path

import pytest

from hellix import detection
from hellix.api import investigate
from hellix.ingest import parse
from hellix.shape import drift, summarize


def test_query_privacy_and_drift():
    data = json.dumps(
        {
            "uid": "eg",
            "trans_depth": 2,
            "ts": 1735000123,
            "host": "example.test",
            "uri": "/items?code=never_show_this&b=12",
        }
    )
    event = parse(data)[0]
    assert event.shape.parameters == 2 and "never_show_this" not in event.model_dump_json()
    assert summarize("/items").query_bytes == 0
    assert detection.normalize("https://local/items?key=123") == "/items"
    profile = json.loads(Path("docs/shape-benchmark.json").read_text())["reference"]
    assert drift([(1,) * 12], profile)["state"] == "insufficient data"
    assert drift([(i,) * 12 for i in range(1000, 1100)], profile)["state"] == "shift detected"


def test_no_model_dependency(monkeypatch):
    raw = Path("bench/demo.jsonl").read_bytes()

    def broken():
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(detection, "load", broken)
    result = investigate(raw, False, sample=True)
    assert result["model"]["state"] == "error"
    assert result["cases"][0]["verdict"] == "Impact confirmed"


def test_corrupt_artifact_rejected(tmp_path):
    (tmp_path / "manifest.json").write_bytes(Path("docs/path-benchmark.json").read_bytes())
    (tmp_path / "text.onnx").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="checksum"):
        detection.Ensemble(tmp_path)


def test_live_shadow_bundle():
    if not detection.BUNDLE.exists():
        pytest.skip("Install local training artifacts first")
    model = detection.load()
    p = list(model.predict(["/one", "/two", "/one"]))
    assert p[0] == p[-1] and all(0 <= s["score"] <= 1 for s in p)
