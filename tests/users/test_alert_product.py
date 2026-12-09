"""An alert needs a product that exists: users asks products through its API."""

import io
import json
from urllib.error import HTTPError, URLError

import pytest

from app.main import app
from app.security import create_token
from app.users import products_client
from app.users.router import product_exists_lookup

ANA = {"email": "ana@example.com", "name": "Ana", "password": "secret123"}


def alert_of(user_id, product_id=7):
    return {"user_id": user_id, "product_id": product_id, "target_price": "5.00"}


def create_user(client):
    user = client.post("/api/users", json=ANA).json()
    client.headers["Authorization"] = f"Bearer {user['token']}"  # act as this user
    return user


def use_products(lookup):
    app.dependency_overrides[product_exists_lookup] = lambda: lookup


# ---------- The route ----------


def test_alert_for_an_existing_product_is_created(client):
    user = create_user(client)
    use_products(lambda product_id: product_id == 7)
    assert client.post("/api/users/alerts", json=alert_of(user["id"], 7)).status_code == 201


def test_alert_for_an_unknown_product_is_404_and_not_saved(client):
    user = create_user(client)
    use_products(lambda product_id: False)
    response = client.post("/api/users/alerts", json=alert_of(user["id"]))
    assert response.status_code == 404
    assert response.json() == {"detail": "Product not found"}
    assert client.get("/api/users/alerts").json() == []


def test_unknown_user_is_still_404_first(client):
    client.headers["Authorization"] = f"Bearer {create_token(99)}"  # a user that does not exist
    use_products(lambda product_id: False)
    response = client.post("/api/users/alerts", json=alert_of(99))
    assert response.json() == {"detail": "User not found"}


def test_alert_when_products_is_down_is_503_and_not_saved(client):
    user = create_user(client)

    def products_down(product_id):
        raise products_client.ProductsUnavailable("down")

    use_products(products_down)
    response = client.post("/api/users/alerts", json=alert_of(user["id"]))
    assert response.status_code == 503
    assert response.json() == {"detail": "Products are not available right now"}
    assert client.get("/api/users/alerts").json() == []


# ---------- The client of the products API ----------


def http_error(code, body):
    return HTTPError("url", code, "error", {}, io.BytesIO(json.dumps(body).encode()))


def test_client_finds_an_existing_product(monkeypatch):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        return io.BytesIO(b"{}")

    monkeypatch.setattr(products_client, "urlopen", fake_urlopen)
    assert products_client.product_exists(3) is True
    assert calls[0].endswith("/api/products/3")


def test_client_unknown_product_is_false(monkeypatch):
    def fake_urlopen(url, timeout):
        raise http_error(404, {"detail": "Product not found"})

    monkeypatch.setattr(products_client, "urlopen", fake_urlopen)
    assert products_client.product_exists(3) is False


@pytest.mark.parametrize(
    "error",
    [
        http_error(404, {"detail": "Not Found"}),  # the route is missing: products not deployed
        http_error(500, {"detail": "boom"}),
        URLError("refused"),
        TimeoutError(),
    ],
)
def test_client_problems_raise_products_unavailable(monkeypatch, error):
    def fake_urlopen(url, timeout):
        raise error

    monkeypatch.setattr(products_client, "urlopen", fake_urlopen)
    with pytest.raises(products_client.ProductsUnavailable):
        products_client.product_exists(3)
