from fastapi.testclient import TestClient

from backend.app import create_app
from backend.provider import Generation


def test_project_generation_returns_source_and_rejects_prose(monkeypatch):
    class Model:
        def generate(self, messages, schema, *, max_tokens):
            assert max_tokens >= 1000
            assert "Miss Minutes" in messages[0]["content"]
            assert "acceptance-test evidence" in messages[0]["content"]
            return Generation(messages[-1]["content"], None, None)

    monkeypatch.setenv("LOKI_PROVIDER", "ollama")
    with TestClient(create_app(local=True, provider=Model())) as client:
        html = "<html><body>Hello</body></html>"
        assert client.post("/api/work/generate", json={"brief": html}).json() == {"html": html}
        assert client.post("/api/work/generate", json={"brief": "Here is a plan"}).status_code == 422
