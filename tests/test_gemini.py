import httpx
import pytest

from backend.app import GroundedAnswer
from backend.provider import Gemini


@pytest.mark.parametrize("repository", [False, True])
def test_gemini_request(monkeypatch, repository):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    monkeypatch.setenv("GEMINI_MODEL", "fixture-model")
    schema = GroundedAnswer.model_json_schema() if repository else None
    answer = '{"answer":"Found","citations":[],"not_established":[]}' if repository else "Hello"

    def post(url, *, headers, json, timeout):
        assert url == "https://generativelanguage.googleapis.com/v1beta/models/fixture-model:generateContent"
        assert headers == {"x-goog-api-key": "fixture-key"}
        assert json["systemInstruction"]["parts"] == [{"text": "Be concise."}]
        assert [m["role"] for m in json["contents"]] == ["user", "model", "user"]
        config = json["generationConfig"]
        if repository:
            assert config["responseMimeType"] == "application/json"
            assert config["responseJsonSchema"] == schema
        else:
            assert "responseMimeType" not in config
        parts = [{"thought": True, "text": "internal"}, {"text": answer}]
        payload = {"candidates": [{"finishReason": "STOP", "content": {"parts": parts}}],
                   "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 8}}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    messages = [{"role": role, "content": text} for role, text in [
        ("system", "Be concise."), ("user", "Hi"), ("assistant", "Hello"), ("user", "Explain.")]]
    result = Gemini().generate(messages, schema)
    assert (result.text, result.prompt_tokens, result.completion_tokens) == (answer, 30, 8)


def test_gemini_rejects_truncated_reply(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")

    def post(url, **kwargs):
        candidate = {"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "partial"}]}}
        return httpx.Response(200, json={"candidates": [candidate]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ValueError):
        Gemini().generate([{"role": "system", "content": "Be concise."},
                           {"role": "user", "content": "Hi"}], None)
