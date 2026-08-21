import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from llm import LLMResponseError, LLMTimeoutError
from main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_post_and_get_entries_with_mocked_llm(client, monkeypatch):
    def fake_generate(text: str):
        assert "standup" in text.lower()
        return {
            "summary": "Team discussed sprint progress.",
            "tags": ["standup", "sprint", "team"],
        }

    monkeypatch.setattr("main.generate_summary_and_tags", fake_generate)

    create_resp = client.post("/entries", json={"text": "Daily standup notes about the sprint."})
    assert create_resp.status_code == 200
    created = create_resp.json()
    assert created["summary"] == "Team discussed sprint progress."
    assert created["tags"] == ["standup", "sprint", "team"]
    assert created["text"] == "Daily standup notes about the sprint."
    assert "id" in created
    assert "created_at" in created

    list_resp = client.get("/entries")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == created["id"]
    assert items[0]["summary"] == created["summary"]
    assert items[0]["tags"] == created["tags"]
    assert "text" not in items[0]

    detail_resp = client.get(f"/entries/{created['id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["text"] == created["text"]


def test_post_rejects_empty_text(client):
    resp = client.post("/entries", json={"text": "   "})
    assert resp.status_code == 400


def test_post_returns_502_when_llm_invalid(client, monkeypatch):
    def fake_generate(_text: str):
        raise LLMResponseError("The AI returned an invalid response. Please try again.")

    monkeypatch.setattr("main.generate_summary_and_tags", fake_generate)
    resp = client.post("/entries", json={"text": "Some valid length of notes."})
    assert resp.status_code == 502
    assert client.get("/entries").json() == []


def test_post_returns_504_on_timeout(client, monkeypatch):
    def fake_generate(_text: str):
        raise LLMTimeoutError("The AI request timed out.")

    monkeypatch.setattr("main.generate_summary_and_tags", fake_generate)
    resp = client.post("/entries", json={"text": "Some valid length of notes."})
    assert resp.status_code == 504
