import subprocess

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture
def client(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    git("init", "-q")
    (tmp_path / "README.md").write_text("Work schema fixture\n")
    git("add", "README.md")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
    with TestClient(create_app(local=True, repo=tmp_path)) as test_client:
        yield test_client


def test_schema_test_runs_the_rule_against_an_in_memory_database(client):
    response = client.post("/api/work/schema-test", json={
        "requirement_version": 2,
        "minimum_shared_slots": 2,
        "team_slots": ["Mon 10:00", "Tue 14:00", "Thu 11:00", "Mon 10:00"],
        "candidates": [
            {"name": "Asha", "slots": ["Mon 10:00", "Wed 09:00", "Mon 10:00"]},
            {"name": "Ravi", "slots": ["Tue 14:00", "Thu 11:00"]},
            {"name": "Mira", "slots": ["Mon 10:00", "Tue 14:00", "Thu 11:00"]},
        ],
    })

    assert response.status_code == 200
    result = response.json()
    assert result["requirement_version"] == 2
    assert result["candidates"] == [
        {"name": "Asha", "shared_slots": 1},
        {"name": "Ravi", "shared_slots": 2},
        {"name": "Mira", "shared_slots": 3},
    ]
    assert result["eligible_candidates"] == ["Ravi", "Mira"]
    assert result["constraint_enforced"] is True
    assert "CREATE TABLE work_requirement" in result["schema_sql"]


def test_schema_test_rejects_invalid_threshold_and_duplicate_candidate_names(client):
    base = {
        "requirement_version": 1,
        "minimum_shared_slots": 2,
        "team_slots": ["Mon 10:00"],
        "candidates": [{"name": "Asha", "slots": ["Mon 10:00"]}],
    }

    invalid_threshold = client.post("/api/work/schema-test", json={**base, "minimum_shared_slots": 0})
    duplicate_names = client.post("/api/work/schema-test", json={
        **base,
        "candidates": [{"name": "Asha", "slots": []}, {"name": "Asha", "slots": ["Mon 10:00"]}],
    })

    assert invalid_threshold.status_code == 422
    assert duplicate_names.status_code == 422
