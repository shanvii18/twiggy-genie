import os
import tempfile
from datetime import datetime, timedelta, timezone

# Must run before the app is imported, so tests never touch the real database.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"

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
