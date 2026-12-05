"""Pytest fixtures for SmokeTrace AI synthetic backend tests."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402
from app.db.database import init_db, session_scope  # noqa: E402
from app.services.synthetic_data import seed_synthetic_database  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _setup_test_db():
    init_db()
    with session_scope() as db:
        seed_synthetic_database(db, seed=42, force_reset=True)
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
