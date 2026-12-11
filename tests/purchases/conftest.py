"""Setup for the purchases tests: two signed-up users, and the client signed in as the first.

Every purchases route needs the login token. Ana (user 1) is signed in by default;
client.bob holds the headers of Bob (user 2) for the tests that need a second user.
"""

import pytest

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}
BOB = {"email": "bob@example.com", "name": "Bob", "password": "secret123"}


def sign_up(client, person):
    response = client.post("/api/users", json=person)
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture(autouse=True)
def signed_in(request):
    if "client" not in request.fixturenames:
        yield
        return
    client = request.getfixturevalue("client")
    client.headers.update(sign_up(client, ANA))
    client.bob = sign_up(client, BOB)
    yield
