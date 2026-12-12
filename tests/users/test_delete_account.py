"""Deleting an account also deletes the user's data in the other modules."""

from urllib.error import HTTPError, URLError

import pytest

from app.main import app
from app.users import account_data_client
from app.users.router import account_data_remover

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}


def sign_up(client, **changes):
    user = client.post("/api/users", json={**ANA, **changes}).json()
    return user["id"], {"Authorization": f"Bearer {user['token']}"}


def test_deleting_the_account_removes_the_data_with_the_users_token(client, removed_account_data):
    user_id, headers = sign_up(client)
    assert client.delete(f"/api/users/{user_id}", headers=headers).status_code == 204
    assert removed_account_data == [(user_id, headers["Authorization"])]


def test_nothing_is_removed_for_another_user(client, removed_account_data):
    ana_id, _ = sign_up(client)
    _, bob = sign_up(client, email="bob@example.com")
    assert client.delete(f"/api/users/{ana_id}", headers=bob).status_code == 403
    assert client.delete(f"/api/users/{ana_id}").status_code == 401
    assert removed_account_data == []


def test_the_account_stays_if_the_data_cannot_be_removed(client):
    def fails(user_id, authorization):
        raise account_data_client.AccountDataUnavailable("baskets is down")

    app.dependency_overrides[account_data_remover] = lambda: fails
    user_id, headers = sign_up(client)
    response = client.delete(f"/api/users/{user_id}", headers=headers)
    assert response.status_code == 503
    assert "not deleted" in response.json()["detail"]
    assert client.get(f"/api/users/{user_id}", headers=headers).status_code == 200


# ---------- The HTTP calls ----------


class Answer:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_it_calls_purchases_and_baskets_with_the_token(monkeypatch):
    sent = []

    def fake_urlopen(request, timeout):
        sent.append((request.get_method(), request.full_url, request.get_header("Authorization")))
        return Answer()

    monkeypatch.setattr(account_data_client, "urlopen", fake_urlopen)
    account_data_client.delete_account_data(7, "Bearer abc")
    base = account_data_client.config.API_BASE_URL
    assert sent == [
        ("DELETE", f"{base}/api/purchases?user_id=7", "Bearer abc"),
        ("DELETE", f"{base}/api/baskets?user_id=7", "Bearer abc"),
    ]


@pytest.mark.parametrize(
    "error",
    [HTTPError("url", 405, "Method Not Allowed", {}, None), URLError("refused"), TimeoutError()],
)
def test_any_failed_call_is_reported(monkeypatch, error):
    def fake_urlopen(request, timeout):
        raise error

    monkeypatch.setattr(account_data_client, "urlopen", fake_urlopen)
    with pytest.raises(account_data_client.AccountDataUnavailable):
        account_data_client.delete_account_data(7, "Bearer abc")
