"""Setup for the products tests: the client is signed in, because adding, changing and
deleting a product needs the login token. Reading, searching and matching stay public
(tests/products/test_auth.py).
"""

import pytest

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}


@pytest.fixture(autouse=True)
def signed_in(request):
    if "client" not in request.fixturenames:
        yield
        return
    client = request.getfixturevalue("client")
    response = client.post("/api/users", json=ANA)
    assert response.status_code == 201
    client.headers["Authorization"] = f"Bearer {response.json()['token']}"
    yield
