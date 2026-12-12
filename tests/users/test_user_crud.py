"""Login, and reading, changing and deleting one user or one price alert."""

from app.security import create_token

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}


def act_as(client, token):
    client.headers["Authorization"] = f"Bearer {token}"


def create_user(client, **changes):
    """Sign up a user and act as them from now on. Returns the user without the token."""
    response = client.post("/api/users", json={**ANA, **changes})
    assert response.status_code == 201
    user = response.json()
    act_as(client, user.pop("token"))
    return user


def sign_in(client, email):
    """Act as an existing user, logging in like the app does."""
    response = client.post("/api/users/login", json={"email": email, "password": "secret123"})
    act_as(client, response.json()["token"])


def create_alert(client, user_id, product_id=1, target_price="5.00"):
    alert = {"user_id": user_id, "product_id": product_id, "target_price": target_price}
    response = client.post("/api/users/alerts", json=alert)
    assert response.status_code == 201
    return response.json()


# ---------- Login ----------


def test_login_returns_the_user_without_the_password(client):
    user = create_user(client)
    response = client.post(
        "/api/users/login", json={"email": "ANA@example.com", "password": "secret123"}
    )
    assert response.status_code == 200
    assert {k: v for k, v in response.json().items() if k != "token"} == user
    assert "password" not in response.text


def test_login_with_a_wrong_password_is_401(client):
    create_user(client)
    response = client.post("/api/users/login", json={"email": ANA["email"], "password": "wrong-pw"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong email or password"}


def test_login_with_an_unknown_email_gives_the_same_401(client):
    response = client.post("/api/users/login", json={"email": "nobody@x.com", "password": "x"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong email or password"}


# ---------- One user ----------


def test_read_one_user(client):
    user = create_user(client)
    response = client.get(f"/api/users/{user['id']}")
    assert response.status_code == 200
    assert {k: v for k, v in response.json().items() if k != "token"} == user


def test_read_an_unknown_user_is_404(client):
    act_as(client, create_token(99))
    response = client.get("/api/users/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_update_only_the_fields_sent(client):
    user = create_user(client)
    response = client.patch(f"/api/users/{user['id']}", json={"name": "Ana María"})
    assert response.status_code == 200
    assert response.json()["name"] == "Ana María"
    assert response.json()["email"] == ANA["email"]


def test_new_password_works_for_login_and_the_old_one_does_not(client):
    user = create_user(client)
    client.patch(
        f"/api/users/{user['id']}",
        json={"password": "new-secret-1", "current_password": "secret123"},
    )
    old = client.post("/api/users/login", json={"email": ANA["email"], "password": "secret123"})
    new = client.post("/api/users/login", json={"email": ANA["email"], "password": "new-secret-1"})
    assert old.status_code == 401
    assert new.status_code == 200


def test_email_cannot_change_to_one_of_another_user(client):
    create_user(client)
    bob = create_user(client, email="bob@example.com", name="Bob")
    response = client.patch(
        f"/api/users/{bob['id']}",
        json={"email": "ANA@example.com", "current_password": "secret123"},
    )
    assert response.status_code == 409


def test_user_can_keep_their_own_email(client):
    user = create_user(client)
    response = client.patch(f"/api/users/{user['id']}", json={"email": ANA["email"]})
    assert response.status_code == 200


def test_update_checks_the_fields(client):
    user = create_user(client)
    assert client.patch(f"/api/users/{user['id']}", json={"email": "no-at"}).status_code == 422
    assert client.patch(f"/api/users/{user['id']}", json={"password": "short"}).status_code == 422
    assert client.patch(f"/api/users/{user['id']}", json={"name": ""}).status_code == 422


def test_update_an_unknown_user_is_404(client):
    act_as(client, create_token(99))
    assert client.patch("/api/users/99", json={"name": "X"}).status_code == 404


def test_delete_a_user_also_deletes_their_alerts(client):
    ana = create_user(client)
    create_alert(client, ana["id"])
    bob = create_user(client, email="bob@example.com", name="Bob")  # now acting as Bob
    create_alert(client, bob["id"])

    sign_in(client, ana["email"])
    response = client.delete(f"/api/users/{ana['id']}")
    assert response.status_code == 204
    assert client.get(f"/api/users/{ana['id']}").status_code == 404

    sign_in(client, bob["email"])
    alerts = client.get("/api/users/alerts").json()
    assert [alert["user_id"] for alert in alerts] == [bob["id"]]


def test_delete_an_unknown_user_is_404(client):
    act_as(client, create_token(99))
    assert client.delete("/api/users/99").status_code == 404


def test_words_after_users_are_not_read_as_a_user_id(client):
    create_user(client)
    # /api/users/alerts and /api/users/login keep working next to /api/users/{id}.
    assert client.get("/api/users/alerts").status_code == 200
    assert client.get("/api/users/login").status_code == 405


# ---------- One price alert ----------


def test_read_one_alert(client):
    user = create_user(client)
    alert = create_alert(client, user["id"])
    response = client.get(f"/api/users/alerts/{alert['id']}")
    assert response.status_code == 200
    assert response.json() == alert


def test_read_an_unknown_alert_is_404(client):
    create_user(client)
    response = client.get("/api/users/alerts/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Price alert not found"}


def test_change_the_target_price(client):
    user = create_user(client)
    alert = create_alert(client, user["id"], target_price="5.00")
    response = client.patch(f"/api/users/alerts/{alert['id']}", json={"target_price": "4.25"})
    assert response.status_code == 200
    assert response.json()["target_price"] == "4.25"
    assert response.json()["is_active"] is True


def test_pause_an_alert(client):
    user = create_user(client)
    alert = create_alert(client, user["id"])
    response = client.patch(f"/api/users/alerts/{alert['id']}", json={"is_active": False})
    assert response.json()["is_active"] is False


def test_alert_update_checks_the_price(client):
    user = create_user(client)
    alert = create_alert(client, user["id"])
    for price in ["0", "-1", "1.999"]:
        response = client.patch(f"/api/users/alerts/{alert['id']}", json={"target_price": price})
        assert response.status_code == 422


def test_alert_currency_is_saved_in_capitals(client):
    user = create_user(client)
    alert = create_alert(client, user["id"])
    response = client.patch(f"/api/users/alerts/{alert['id']}", json={"currency": "usd"})
    assert response.json()["currency"] == "USD"


def test_delete_an_alert(client):
    user = create_user(client)
    alert = create_alert(client, user["id"])
    assert client.delete(f"/api/users/alerts/{alert['id']}").status_code == 204
    assert client.get(f"/api/users/alerts/{alert['id']}").status_code == 404


def test_delete_an_unknown_alert_is_404(client):
    create_user(client)
    assert client.delete("/api/users/alerts/99").status_code == 404
