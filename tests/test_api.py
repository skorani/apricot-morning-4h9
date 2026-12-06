"""Tests for the web layer, using FastAPI's test client. No real LLM is called."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app, get_db, get_settings

TEST_SETTINGS = Settings(db_path=":memory:", data_dir="data", llm_enabled=False,
                         llm_base_url="http://test", llm_api_key="test", llm_model="test-model")


@pytest.fixture
def client(conn):
    """A test client that uses the small test database and has the LLM switched off."""
    app.dependency_overrides[get_db] = lambda: conn
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_chat_returns_an_answer(client):
    response = client.post("/chat", json={"question": "Recommend action movies from 2015"})
    assert response.status_code == 200
    body = response.json()
    assert body["intent"]["type"] == "recommend"
    assert body["movies"][0]["title"] == "Mad Max: Fury Road"
    assert body["used_llm"] is False


def test_out_of_scope_question(client):
    body = client.post("/chat", json={"question": "What is the weather today?"}).json()
    assert body["intent"]["type"] == "out_of_scope" and body["movies"] == []


def test_blank_or_missing_question_is_rejected(client):
    assert client.post("/chat", json={"question": "   "}).status_code == 422
    assert client.post("/chat", json={}).status_code == 422


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200 and response.json()["status"] == "ok"