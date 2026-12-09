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
from app.prices.router import exists_lookups  # noqa: E402


@pytest.fixture(autouse=True)
def prices_sees_every_product_and_store():
    """Prices asks products and stores over HTTP if an item exists, and the tests run
    without a server. So by default every product and store exists; the tests of that
    check (tests/prices/test_offer_checks.py) replace this with their own fakes."""
    app.dependency_overrides[exists_lookups] = lambda: {
        "product": lambda product_id: True,
        "store": lambda store_id: True,
    }
    yield
    app.dependency_overrides.pop(exists_lookups, None)


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
