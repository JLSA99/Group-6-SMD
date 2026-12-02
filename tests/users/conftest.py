"""Setup for the users tests: products is replaced by a fake, so no test needs a real server."""

import pytest

from app.main import app
from app.users.router import product_exists_lookup


@pytest.fixture(autouse=True)
def every_product_exists():
    """By default every product exists. The tests of the product check change this."""
    app.dependency_overrides[product_exists_lookup] = lambda: lambda product_id: True
    yield
    app.dependency_overrides.pop(product_exists_lookup, None)
