from datetime import datetime, timedelta, timezone

from app.security import create_token
from app.users.schemas import as_utc
from app.users.service import check_password, hash_password

NEW_USER = {"email": "Ana@Example.com", "name": "Ana", "password": "secret123"}


def create_user(client):
    response = client.post("/api/users", json=NEW_USER)
    assert response.status_code == 201
    user = response.json()
    client.headers["Authorization"] = f"Bearer {user['token']}"  # act as this user
    return user


# ---------- Passwords ----------


def test_password_hash_is_not_the_password():
    stored = hash_password("secret123")
    assert "secret123" not in stored
    assert check_password("secret123", stored)
    assert not check_password("wrong-password", stored)


# ---------- Timestamps ----------


def test_timestamps_are_always_utc():
    noon_utc = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
    madrid = timezone(timedelta(hours=1))
    assert as_utc(datetime(2026, 11, 30, 12, 0)) == noon_utc
    assert as_utc(datetime(2026, 11, 30, 13, 0, tzinfo=madrid)) == noon_utc


# ---------- Users ----------


def test_create_user_never_returns_the_password(client):
    user = create_user(client)
    assert user["email"] == "ana@example.com"
    assert "password" not in user
    assert "password_hash" not in user
    assert user["created_at"].endswith("Z")


def test_email_must_be_unique(client):
    create_user(client)
    response = client.post("/api/users", json=NEW_USER)
    assert response.status_code == 409


def test_invalid_email_and_short_password_are_rejected(client):
    bad = {"email": "not-an-email", "name": "Ana", "password": "123"}
    response = client.post("/api/users", json=bad)
    assert response.status_code == 422


def test_list_users(client):
    create_user(client)
    response = client.get("/api/users")
    assert response.status_code == 200
    assert len(response.json()) == 1


# ---------- Price alerts ----------


def test_create_alert_returns_money_as_string(client):
    user = create_user(client)
    alert = {"user_id": user["id"], "product_id": 7, "target_price": "999.00", "currency": "eur"}
    response = client.post("/api/users/alerts", json=alert)
    assert response.status_code == 201
    body = response.json()
    assert body["target_price"] == "999.00"
    assert body["currency"] == "EUR"
    assert body["is_active"] is True
    assert body["created_at"].endswith("Z")


def test_alert_needs_an_existing_user(client):
    # A valid token of a user that does not exist (for example a deleted account).
    client.headers["Authorization"] = f"Bearer {create_token(99)}"
    alert = {"user_id": 99, "product_id": 7, "target_price": "10.00"}
    response = client.post("/api/users/alerts", json=alert)
    assert response.status_code == 404


def test_alert_price_must_be_positive(client):
    user = create_user(client)
    alert = {"user_id": user["id"], "product_id": 7, "target_price": "-5"}
    response = client.post("/api/users/alerts", json=alert)
    assert response.status_code == 422


def test_list_alerts_filtered_by_user(client):
    user = create_user(client)
    other = client.post(
        "/api/users", json={"email": "bob@example.com", "name": "Bob", "password": "secret123"}
    ).json()
    mine = {"Authorization": f"Bearer {user['token']}"}
    theirs = {"Authorization": f"Bearer {other['token']}"}
    client.post(
        "/api/users/alerts",
        json={"user_id": user["id"], "product_id": 1, "target_price": "50.00"},
        headers=mine,
    )
    client.post(
        "/api/users/alerts",
        json={"user_id": other["id"], "product_id": 2, "target_price": "60.00"},
        headers=theirs,
    )

    response = client.get(f"/api/users/alerts?user_id={user['id']}")
    assert response.status_code == 200
    alerts = response.json()
    assert len(alerts) == 1
    assert alerts[0]["product_id"] == 1
