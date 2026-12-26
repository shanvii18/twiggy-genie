import os
import tempfile
from datetime import datetime, timedelta, timezone

# Must run before the app is imported, so tests never touch the real database.
# CI sets TEST_DATABASE_URL to run the same tests on Postgres.
os.environ["DATABASE_URL"] = (
    os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
)
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["PUBLIC_URL"] = "http://localhost:8000"
# A developer's .env must never make the tests call a real LLM.
os.environ["GEMINI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "fake"
# Tests make many users from one address.
os.environ["EVAL_TOKEN_PER_MINUTE"] = "100000"
os.environ["CHAT_PER_MINUTE"] = "100000"

import pytest
from fastapi.testclient import TestClient

from app import services
from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def new_user(client):
    """Make a fresh eval user and return its auth header."""
    def make(city="Bengaluru", diet="nonveg", allergens=(), budget=None):
        body = {"city": city, "diet": diet, "allergens": list(allergens), "budget": budget}
        token = client.post("/api/eval/token", json=body).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    return make


@pytest.fixture
def clock(monkeypatch):
    """Freeze time. clock(30) moves it 30 seconds ahead."""
    now = [datetime.now(timezone.utc)]
    monkeypatch.setattr(services, "utc_now", lambda: now[0])

    def forward(seconds):
        now[0] += timedelta(seconds=seconds)

    return forward
