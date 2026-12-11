import json as codec
import subprocess

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import GroundedAnswer, create_app, verify

QUESTION = "How are team-matching skills scored?"


@pytest.mark.parametrize("chunk_id,accepted", [("C1", True), ("C99", False)])
def test_citation_membership(chunk_id, accepted):
    parsed = GroundedAnswer(answer="It adds points.", citations=[{"chunk_id": chunk_id, "claim": "It adds points."}], not_established=[])
    _, citations, gaps, rejected = verify(parsed, [{"chunk_id": "C1", "path": "matching.py"}])
    assert bool(citations) == accepted
    assert bool(gaps) != accepted
    assert rejected == ([] if accepted else ["C99"])


@pytest.fixture
def session(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()
    git("init", "-q")
    (tmp_path / "matching.py").write_text("def score(skills, proficiency):\n    points = 3 * proficiency\n    return points\n")
    git("add", "matching.py")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
    calls = []

    def post(url, json, **kwargs):
        if url.endswith("/api/show"):
            payload = {"capabilities": ["completion"]}
        else:
            assert url.endswith("/api/chat")
            calls.append(json)
            text = "A composite key uses multiple columns."
            if "format" in json:
                grounded = codec.loads(json["messages"][-1]["content"])
                if "scored" in grounded["question"]:
                    text = codec.dumps(dict(answer="Three times proficiency.", citations=[
                        dict(claim="Three points per level.", chunk_id=grounded["passages"][0]["chunk_id"])], not_established=[]))
                else:
                    text = codec.dumps(dict(answer="Unknown.", citations=[], not_established=[grounded["question"]]))
            payload = {"message": {"content": text}, "prompt_eval_count": 12, "eval_count": 6}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr("backend.provider.httpx.post", post)
    with TestClient(create_app(local=True, repo=tmp_path)) as client:
        yield client, calls, git("rev-parse", "HEAD")


def test_general(session):
    client, calls, _ = session
    res = client.post("/api/chat", json={"question": "What is a composite key?"}).json()
    assert res["scope"] == "general" and res["passages"] == []
    assert "format" not in calls[0] and res["metrics"]["completion_tokens"] == 6
    assert "Miss Minutes" in calls[0]["messages"][0]["content"]
    assert "acceptance-test evidence" in calls[0]["messages"][0]["content"]


def test_followup(session):
    client, calls, _ = session
    history = [{"role": "user", "content": "What is a composite key?"}, {"role": "assistant", "content": "A key with multiple columns."}]
    res = client.post("/api/chat", json={"question": "Give me an example.", "history": history}).json()
    assert res["scope"] == "general" and calls[0]["messages"][1:-1] == history


def test_repository(session):
    client, calls, sha = session
    res = client.post("/api/chat", json={"question": QUESTION}).json()
    p = res["citations"][0]
    assert res["scope"] == "repository" and calls[0]["format"]["additionalProperties"] is False
    assert "Miss Minutes" in calls[0]["messages"][0]["content"]
    assert (p["path"], p["start_line"], p["end_line"], p["commit_sha"]) == ("matching.py", 1, 3, sha)
    assert "3 * proficiency" in p["snippet"] and p["score"] > 0
    assert res["passages"][0]["chunk_id"] == p["chunk_id"]


@pytest.mark.parametrize("question", ["Who invented this repo's skill score?", "What was its deployment cost?",
                                      "What were the authors paid for matching?", "When was scoring approved?"])
def test_unanswerable(session, question):
    client, _, _ = session
    res = client.post("/api/chat", json={"mode": "repository", "question": question}).json()
    assert res["not_established"] and not res["citations"]


def test_missing_citation_is_an_evidence_gap():
    parsed = GroundedAnswer(answer="An unsupported assertion.", citations=[], not_established=[])
    answer, citations, gaps, rejected = verify(parsed, [])
    assert answer != parsed.answer
    assert gaps and not citations and not rejected


def test_repository_followup(session):
    client, calls, _ = session
    history = [{"role": "user", "content": QUESTION, "scope": "repository"},
               {"role": "assistant", "content": "Three times proficiency.", "scope": "repository"}]
    res = client.post("/api/chat", json={"question": "Why is that?", "history": history}).json()
    assert res["scope"] == "repository" and res["passages"]
    assert "skills" in res["query_terms"] and calls[0]["messages"][1]["content"] == QUESTION


def test_polled_chat_generates_once(session):
    from time import monotonic, sleep

    client, calls, _ = session
    submitted = client.post("/api/chat/jobs", json={"question": "What is a key?"})
    assert submitted.status_code == 202
    url = "/api/chat/jobs/" + submitted.json()["id"]
    deadline = monotonic() + 5
    while (response := client.get(url)).status_code == 202:
        assert monotonic() < deadline
        sleep(.01)
    assert response.status_code == 200
    assert response.json()["answer"] == "A composite key uses multiple columns."
    assert client.get(url).json() == response.json()
    assert len(calls) == 1


def test_generation_timeout_keeps_repository_passages(session, monkeypatch):
    client, _, _ = session

    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr("backend.provider.Ollama.generate", timeout)
    result = client.post("/api/chat", json={"question": QUESTION}).json()
    assert result["passages"] and not result["citations"]
    assert "timed out" in result["not_established"][0]
    general = client.post("/api/chat", json={"question": "Hello"})
    assert general.status_code == 502 and "timed out" in general.json()["detail"]


def test_provider_switch_is_per_request(monkeypatch):
    from backend.provider import Generation
    monkeypatch.setenv("LOKI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "fixture")
    for name in ("Gemini", "Ollama"):
        monkeypatch.setattr(f"backend.provider.{name}.generate",
                            lambda *_, name=name: Generation(name, 1, 1))
    with TestClient(create_app(local=True)) as client:
        for choice, expected in [({}, "Gemini"), ({"provider": "ollama"}, "Ollama"), ({}, "Gemini")]:
            data = client.post("/api/chat", json={"question": "Hi", **choice}).json()
            assert data["answer"] == data["provider"] == expected
