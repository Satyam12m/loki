from uuid import UUID

import httpx
from fastapi.testclient import TestClient

from backend.app import create_app


def test_public_account_boundary(monkeypatch):
    for name in ("ALL_PROXY", "all_proxy", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SUPABASE_URL", "https://auth.example")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "public-test-key")

    async def lookup(client, url, headers):
        token = headers["Authorization"].split()[-1]
        request = httpx.Request("GET", url)
        if token not in {"1", "2"}:
            return httpx.Response(401, request=request)
        return httpx.Response(200, request=request, json={
            "id": str(UUID(int=int(token))), "app_metadata": {"providers": ["github"]}})

    monkeypatch.setattr(httpx.AsyncClient, "get", lookup)
    alice = {"Authorization": "Bearer 1"}
    bob = {"Authorization": "Bearer 2"}
    with TestClient(create_app()) as client:
        assert client.get("/api/repositories").status_code == 401
        assert client.get("/api/repositories", headers={"Authorization": "Bearer invalid"}).status_code == 401
        url = "/api/chat/jobs"
        payload = {"question": "xyzzyzzzzzz", "mode": "repository"}
        response = client.post(url, headers=alice, json=payload)
        assert response.status_code == 202
        job = url + "/" + response.json()["id"]
        assert client.get(job, headers=bob).status_code == 404
        assert client.get(job, headers=alice).status_code in (200, 202)
        for _ in range(9):
            client.post("/api/work/schema-test", headers=alice, json={})
        assert client.post(url, headers=alice, json=payload).status_code == 429
        assert client.post(url, headers=bob, json=payload).status_code == 202
