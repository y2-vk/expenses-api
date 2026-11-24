import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "test.db")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def sample(client):
    """Three expenses across two months and two categories."""
    rows = [
        {"description": "Coffee beans", "amount_cents": 1250, "category": "Food", "spent_on": "2026-11-03"},
        {"description": "Bus pass", "amount_cents": 4000, "category": "Travel", "spent_on": "2026-11-04"},
        {"description": "Lunch", "amount_cents": 900, "category": "food", "spent_on": "2026-12-01"},
    ]
    created = [client.post("/expenses", json=row).json() for row in rows]
    return created
