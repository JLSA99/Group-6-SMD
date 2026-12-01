"""Common setup for all the tests.

The tests use their own SQLite file, never the real database.
Every test starts with empty tables.
"""

import os
import tempfile

# This must happen before the app is imported, because the app reads
# DATABASE_URL when it starts.
TEST_DB = os.path.join(tempfile.gettempdir(), "shopping_detective_test.db")
os.environ["DATABASE_URL"] = "sqlite:///" + TEST_DB

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
