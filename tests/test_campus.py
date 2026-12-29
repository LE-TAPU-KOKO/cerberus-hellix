import json
import pytest
from test_api import request
from hellix import campus, protect, workspace, companion


def post(page, **data):
    return request(
        "POST", "/api/protect/campus/" + page, headers={"X-Hellix": "protect"}, json=data
    )


@pytest.mark.parametrize(
    ("pages", "hit"),
    [
        (["timetable", "library"], False),
        (["marks"] * 4, False),
        (["exams", "marks"], False),
        (["records", "marks", "library", "exams"], True),
    ],
)
def test_portal(tmp_path, monkeypatch, pages, hit):
    monkeypatch.setattr(workspace, "DB", tmp_path / "db")
    token = post("begin").json()["token"]
    assert post("marks", token=token, status=403).status_code == 409
    for page in pages:
        response = post(page, token=token)
        assert response.status_code == (200 if page in {"library", "timetable"} else 403)
    assert bool(response.json()["refs"]) == hit
    doc = post("finish", token=token).json()
    assert post("finish", token=token).status_code == 409
    assert sum(json.loads(line)["kind"] == "alert" for line in doc["raw"].splitlines()) == int(hit)
    result = protect.investigate({"id": doc["id"]}, lambda *_: None)
    assert result["outcome"] == ("Attempted" if hit else "Inconclusive")
    saved = protect.manager.get(doc["id"])
    reply = companion.answer(dict(question="What happened?", digest=result["digest"]), saved)
    assert reply["citations"] == response.json()["refs"]


def test_window():
    rows = [
        dict(when=i * 30, scope="staff", status=403, actor="a", resource=str(i), service="s")
        for i in range(3)
    ]
    assert len(campus.detect(rows[::-1])) == 3
    for k, v in [
        ("when", 60.001),
        ("actor", "b"),
        ("service", "x"),
        ("status", 200),
        ("scope", "public"),
    ]:
        assert not campus.detect([*rows[:2], dict(rows[2], **{k: v})])
