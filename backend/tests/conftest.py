"""Shared test setup. pytest loads this file automatically before any test.

Tests use their OWN temporary database, so they never touch your real twiggy.db.
"""
import os
import tempfile

# These must be set BEFORE the app is imported, because config.py reads them at import time.
_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_db_file}")   # can also test on Postgres
os.environ["SIM_SPEEDUP"] = "1"                 # real-time simulator, so tests control time exactly
os.environ["CONFIRMATION_TTL_SECONDS"] = "300"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    """One test client for the whole run. `with` runs startup: tables + seed + MCP engine."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    """Call make_user({...profile...}) to get auth headers for a brand-new test user."""
    def _make(profile: dict | None = None) -> dict:
        body = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500, **(profile or {})}
        r = client.post("/api/eval/token", json=body)
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}
    return _make


def error_code(response) -> str | None:
    """The `code` inside our {"error": {...}} replies, e.g. "ALLERGEN_VIOLATION"."""
    return response.json().get("error", {}).get("code")
