import json
from urllib.parse import parse_qs, urlsplit

import pytest
from test_api import request

from hellix import openrouter as glm
from hellix.companion import intent


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    monkeypatch.setattr(glm, "_session", None)
    monkeypatch.setattr(glm, "_pending", None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)


def test_login_lifetime_and_permissions(monkeypatch):
    headers = {"X-Hellix": "protect", "host": "127.0.0.1:8731"}
    assert request("POST", "/api/glm/connect", json={}).status_code == 403
    assert (
        request(
            "POST", "/api/glm/connect", headers={**headers, "sec-fetch-site": "cross-site"}, json={}
        ).status_code
        == 403
    )
    start = request("POST", "/api/glm/connect", headers=headers, json={}).json()
    q = parse_qs(urlsplit(start["url"]).query)
    assert q["code_challenge_method"] == ["S256"] and q["expiration"] == ["1-day"]
    assert "verifier" not in start["url"]
    assert "unavailable" in glm.complete("bad", "test").headers["location"]
    monkeypatch.setattr(glm, "send", lambda path, body: {"key": "sk-or-training-example"})
    path = "/api/glm/return?code=test&state=" + q["state"][0]
    res = request("GET", path)
    assert res.status_code == 303 and "linked" in res.headers["location"]
    assert "unavailable" in request("GET", path).headers["location"]
    assert glm.status()["available"] and "sk-or-" not in str(glm.status())
    assert not request("POST", "/api/glm/forget", headers=headers, json={}).json()["available"]


def test_only_free_topic_routing(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    calls = []

    def track(path, body, key):
        calls.append((path, body))
        return {
            "choices": [
                {
                    "message": {"content": json.dumps({"choice": "evidence"})},
                    "finish_reason": "stop",
                }
            ]
        }

    monkeypatch.setattr(glm, "send", track)
    assert intent("How do you know?", "openrouter") == ("evidence", "GLM 5.3 Free · OpenRouter")
    path, body = calls[0]
    assert path == "chat/completions" and body["model"] == "z-ai/glm-5.3:free"
    assert body["provider"] == {
        "allow_fallbacks": False,
        "max_price": {"prompt": 0, "completion": 0},
    }
    assert body["reasoning"] == {"effort": "low", "exclude": True}
    assert body["max_tokens"] >= 512
    assert body["messages"][-1]["content"] == "How do you know?"
    monkeypatch.setattr(glm, "send", lambda *a: {"choices": []})
    assert intent("What happened?", "openrouter") == ("summary", "offline fallback")


def test_provider_errors_do_not_echo_sensitive_content(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")

    def denied(*args):
        raise glm.RoutingUnavailable(404, "no match for data policy. Private input")

    monkeypatch.setattr(glm, "send", denied)
    assert intent("What happened?", "openrouter") == (
        "summary",
        "offline fallback · GLM 404 · provider privacy policy",
    )
    assert str(glm.RoutingUnavailable(429, "Private")) == "GLM 429 · rate limit"
