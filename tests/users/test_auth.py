"""Each user sees and changes only their own data: 401 without a token, 403 or 404 for others."""

import pytest

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}
BOB = {"email": "bob@example.com", "name": "Bob", "password": "secret123"}


def sign_up(client, person):
    response = client.post("/api/users", json=person)
    assert response.status_code == 201
    user = response.json()
    return user, {"Authorization": f"Bearer {user['token']}"}


@pytest.fixture
def two_users(client):
    ana, ana_h = sign_up(client, ANA)
    bob, bob_h = sign_up(client, BOB)
    alert = {"user_id": ana["id"], "product_id": 1, "target_price": "5.00"}
    created = client.post("/api/users/alerts", json=alert, headers=ana_h).json()
    return ana, ana_h, bob, bob_h, created


# ---------- Sign-up and login give the token ----------


def test_sign_up_and_login_return_a_token_that_works(client):
    user, headers = sign_up(client, ANA)
    assert client.get(f"/api/users/{user['id']}", headers=headers).status_code == 200
    login = client.post(
        "/api/users/login", json={"email": "ana@example.com", "password": "secret123"}
    )
    assert login.status_code == 200
    token = login.json()["token"]
    ok = client.get(f"/api/users/{user['id']}", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200


def test_the_token_is_never_returned_by_the_other_routes(client):
    user, headers = sign_up(client, ANA)
    assert "token" not in client.get(f"/api/users/{user['id']}", headers=headers).json()
    assert "token" not in client.get("/api/users", headers=headers).json()[0]


# ---------- No token, bad token ----------

OPEN_ROUTES = [
    ("get", "/api/users"),
    ("get", "/api/users/1"),
    ("patch", "/api/users/1"),
    ("delete", "/api/users/1"),
    ("post", "/api/users/alerts"),
    ("get", "/api/users/alerts"),
    ("get", "/api/users/alerts/status?user_id=1"),
    ("get", "/api/users/alerts/triggered?user_id=1"),
    ("get", "/api/users/alerts/1"),
    ("patch", "/api/users/alerts/1"),
    ("delete", "/api/users/alerts/1"),
]


@pytest.mark.parametrize(("method", "path"), OPEN_ROUTES)
def test_every_personal_route_needs_a_token(client, method, path):
    response = getattr(client, method)(path)
    assert response.status_code == 401
    assert response.json() == {"detail": "Sign in first"}


def test_a_bad_token_is_401(client):
    response = client.get("/api/users", headers={"Authorization": "Bearer nonsense"})
    assert response.status_code == 401


# ---------- Only your own data ----------


def test_nobody_reads_changes_or_deletes_another_user(client, two_users):
    ana, ana_h, bob, bob_h, _ = two_users
    assert client.get(f"/api/users/{ana['id']}", headers=bob_h).status_code == 403
    assert (
        client.patch(f"/api/users/{ana['id']}", json={"name": "X"}, headers=bob_h).status_code
        == 403
    )
    assert client.delete(f"/api/users/{ana['id']}", headers=bob_h).status_code == 403
    # Ana is still there and unchanged.
    assert client.get(f"/api/users/{ana['id']}", headers=ana_h).json()["name"] == "Ana"


def test_the_user_list_only_has_yourself(client, two_users):
    ana, ana_h, bob, bob_h, _ = two_users
    assert [u["id"] for u in client.get("/api/users", headers=bob_h).json()] == [bob["id"]]


def test_nobody_creates_an_alert_for_another_user(client, two_users):
    ana, _, _, bob_h, _ = two_users
    alert = {"user_id": ana["id"], "product_id": 1, "target_price": "5.00"}
    assert client.post("/api/users/alerts", json=alert, headers=bob_h).status_code == 403


def test_nobody_reads_the_alerts_of_another_user(client, two_users):
    ana, ana_h, bob, bob_h, _ = two_users
    assert client.get(f"/api/users/alerts?user_id={ana['id']}", headers=bob_h).status_code == 403
    # Without user_id you get your own alerts: Bob has none, Ana has one.
    assert client.get("/api/users/alerts", headers=bob_h).json() == []
    assert len(client.get("/api/users/alerts", headers=ana_h).json()) == 1


def test_nobody_sees_the_status_of_another_users_alerts(client, two_users):
    ana, _, _, bob_h, _ = two_users
    for route in ["status", "triggered"]:
        response = client.get(f"/api/users/alerts/{route}?user_id={ana['id']}", headers=bob_h)
        assert response.status_code == 403


def test_another_users_alert_is_a_404_so_its_id_is_not_revealed(client, two_users):
    _, ana_h, _, bob_h, alert = two_users
    url = f"/api/users/alerts/{alert['id']}"
    assert client.get(url, headers=bob_h).status_code == 404
    assert client.patch(url, json={"is_active": False}, headers=bob_h).status_code == 404
    assert client.delete(url, headers=bob_h).status_code == 404
    # The owner still sees it, and it was not changed.
    assert client.get(url, headers=ana_h).json()["is_active"] is True


def test_the_403_says_it_is_not_your_data(client, two_users):
    ana, _, _, bob_h, _ = two_users
    response = client.get(f"/api/users/{ana['id']}", headers=bob_h)
    assert response.json() == {"detail": "This is not your data"}


def test_a_token_of_a_deleted_user_finds_nothing(client):
    user, headers = sign_up(client, ANA)
    assert client.delete(f"/api/users/{user['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/users/{user['id']}", headers=headers).status_code == 404
    assert client.get("/api/users", headers=headers).json() == []
