"""Setup for the stores tests: the client is signed in, because adding, changing and deleting
a store, and bringing in its prices, needs the login token. Reading stores and comparing a
basket stay public (tests/stores/test_auth.py checks both).
"""

import pytest

SARA = {"email": "sara@example.com", "name": "Sara", "password": "secret123"}


@pytest.fixture(autouse=True)
def signed_in(request):
    # Only for the tests that use the client (the schema tests don't need a login).
    if "client" not in request.fixturenames:
        yield
        return
    client = request.getfixturevalue("client")
    response = client.post("/api/users", json=SARA)
    assert response.status_code == 201
    client.headers["Authorization"] = f"Bearer {response.json()['token']}"
    yield
