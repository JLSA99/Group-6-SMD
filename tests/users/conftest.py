"""Setup for the users tests: other modules are faked, so no test needs a real server."""

import pytest

from app.main import app
from app.users.router import account_data_remover, product_exists_lookup


@pytest.fixture(autouse=True)
def every_product_exists():
    """By default every product exists. The tests of the product check change this."""
    app.dependency_overrides[product_exists_lookup] = lambda: lambda product_id: True
    yield
    app.dependency_overrides.pop(product_exists_lookup, None)


@pytest.fixture(autouse=True)
def removed_account_data():
    """Deleting an account asks purchases and baskets to delete the user's data. The call is
    faked here: the list collects the (user_id, authorization) of every call."""
    calls = []
    app.dependency_overrides[account_data_remover] = lambda: (
        lambda user_id, authorization: calls.append((user_id, authorization))
    )
    yield calls
    app.dependency_overrides.pop(account_data_remover, None)
