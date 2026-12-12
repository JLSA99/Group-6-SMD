"""A new email or password needs the current password, not only the login token."""

import pytest

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}


@pytest.fixture
def ana(client):
    user = client.post("/api/users", json=ANA).json()
    client.headers["Authorization"] = f"Bearer {user['token']}"
    return f"/api/users/{user['id']}"


@pytest.mark.parametrize("change", [{"email": "new@example.com"}, {"password": "new-secret-1"}])
@pytest.mark.parametrize("proof", [{}, {"current_password": "wrong-password"}])
def test_email_and_password_need_the_current_password(client, ana, change, proof):
    assert client.patch(ana, json={**change, **proof}).status_code == 403
    # Nothing changed: the old email and password still sign in.
    assert client.post("/api/users/login", json=ANA).status_code == 200


def test_with_the_current_password_they_change(client, ana):
    change = {"email": "new@example.com", "password": "new-secret-1"}
    proof = {"current_password": ANA["password"]}
    assert client.patch(ana, json={**change, **proof}).status_code == 200
    assert client.post("/api/users/login", json=change | {"name": "Ana"}).status_code == 200


def test_name_and_same_email_need_no_password(client, ana):
    response = client.patch(ana, json={"name": "Ana Maria", "email": "ANA@example.com"})
    assert response.status_code == 200
    assert response.json()["name"] == "Ana Maria"
