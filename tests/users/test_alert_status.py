"""Price alerts against the current lowest price of the prices module.

In the app, users asks prices over HTTP (app/users/prices_client.py). In the tests
there is no server listening, so the lookup is replaced by one that asks the real
prices endpoint through the test client: same API, same answers.
"""

import io
import json
from decimal import Decimal
from urllib.error import HTTPError, URLError

import pytest
from sqlalchemy.dialects import mssql, postgresql, sqlite
from sqlalchemy.orm import Session

from app.main import app
from app.security import create_token
from app.users import prices_client, service
from app.users.router import get_lowest_offer_lookup


@pytest.fixture
def prices(client):
    """Use the real /api/prices/offers/lowest of the test app as the lookup."""

    def lowest_through_the_api(product_id):
        response = client.get("/api/prices/offers/lowest", params={"product_id": product_id})
        if response.status_code == 404:
            return None
        offer = response.json()
        offer["price"] = Decimal(offer["price"])
        return offer

    app.dependency_overrides[get_lowest_offer_lookup] = lambda: lowest_through_the_api
    yield client
    app.dependency_overrides.pop(get_lowest_offer_lookup, None)


def create_user(client, email="ana@example.com"):
    user = {"email": email, "name": "Ana", "password": "secret123"}
    created = client.post("/api/users", json=user).json()
    client.headers["Authorization"] = f"Bearer {created['token']}"  # act as this user
    return created


def create_alert(client, user_id, product_id, target_price):
    alert = {"user_id": user_id, "product_id": product_id, "target_price": target_price}
    return client.post("/api/users/alerts", json=alert).json()


def create_offer(client, product_id, store_id, price):
    offer = {"product_id": product_id, "store_id": store_id, "price": price}
    assert client.post("/api/prices/offers", json=offer).status_code == 201


# ---------- Triggered alerts ----------


def test_alert_is_triggered_when_the_lowest_price_reaches_the_target(prices):
    user = create_user(prices)
    alert = create_alert(prices, user["id"], product_id=1, target_price="5.00")
    create_offer(prices, product_id=1, store_id=1, price="6.00")
    create_offer(prices, product_id=1, store_id=2, price="4.50")

    response = prices.get("/api/users/alerts/triggered", params={"user_id": user["id"]})
    assert response.status_code == 200
    [triggered] = response.json()
    assert triggered["alert_id"] == alert["id"]
    assert triggered["current_price"] == "4.50"
    assert triggered["store_id"] == 2
    assert triggered["difference"] == "-0.50"
    assert triggered["triggered"] is True
    assert triggered["observed_at"].endswith("Z")


def test_price_equal_to_the_target_triggers_the_alert(prices):
    user = create_user(prices)
    create_alert(prices, user["id"], product_id=1, target_price="5.00")
    create_offer(prices, product_id=1, store_id=1, price="5.00")
    response = prices.get("/api/users/alerts/triggered", params={"user_id": user["id"]})
    assert len(response.json()) == 1


def test_alert_above_the_lowest_price_is_not_triggered(prices):
    user = create_user(prices)
    create_alert(prices, user["id"], product_id=1, target_price="3.00")
    create_offer(prices, product_id=1, store_id=1, price="4.00")
    response = prices.get("/api/users/alerts/triggered", params={"user_id": user["id"]})
    assert response.json() == []


def test_triggered_only_shows_alerts_of_that_user(prices):
    ana = create_user(prices)
    create_alert(prices, ana["id"], product_id=1, target_price="10.00")
    bob = create_user(prices, email="bob@example.com")  # now acting as Bob
    create_alert(prices, bob["id"], product_id=1, target_price="10.00")
    create_offer(prices, product_id=1, store_id=1, price="2.00")
    prices.headers["Authorization"] = f"Bearer {ana['token']}"
    response = prices.get("/api/users/alerts/triggered", params={"user_id": ana["id"]})
    assert [alert["user_id"] for alert in response.json()] == [ana["id"]]


# ---------- Status of every alert ----------


def test_status_shows_how_far_each_product_is_from_its_target(prices):
    user = create_user(prices)
    create_alert(prices, user["id"], product_id=1, target_price="5.00")
    create_alert(prices, user["id"], product_id=2, target_price="20.00")
    create_alert(prices, user["id"], product_id=3, target_price="1.00")  # no prices yet
    create_offer(prices, product_id=1, store_id=1, price="7.25")
    create_offer(prices, product_id=2, store_id=1, price="19.99")

    response = prices.get("/api/users/alerts/status", params={"user_id": user["id"]})
    assert response.status_code == 200
    by_product = {alert["product_id"]: alert for alert in response.json()}
    assert by_product[1]["difference"] == "2.25"
    assert by_product[1]["triggered"] is False
    assert by_product[2]["difference"] == "-0.01"
    assert by_product[2]["triggered"] is True
    assert by_product[3]["current_price"] is None
    assert by_product[3]["triggered"] is False


def test_status_of_an_unknown_user_is_404(prices):
    prices.headers["Authorization"] = f"Bearer {create_token(99)}"  # a user that does not exist
    response = prices.get("/api/users/alerts/status", params={"user_id": 99})
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_status_needs_a_user_id(prices):
    create_user(prices)
    assert prices.get("/api/users/alerts/status").status_code == 422


def test_prices_not_reachable_gives_503(client):
    def prices_down(product_id):
        raise prices_client.PricesUnavailable("connection refused")

    app.dependency_overrides[get_lowest_offer_lookup] = lambda: prices_down
    try:
        user = create_user(client)
        create_alert(client, user["id"], product_id=1, target_price="5.00")
        response = client.get("/api/users/alerts/triggered", params={"user_id": user["id"]})
    finally:
        app.dependency_overrides.pop(get_lowest_offer_lookup, None)
    assert response.status_code == 503
    assert response.json() == {"detail": "Prices are not available right now"}


# ---------- The HTTP client to prices ----------


def http_error(code, body):
    return HTTPError("url", code, "error", {}, io.BytesIO(json.dumps(body).encode()))


def test_client_reads_the_lowest_offer(monkeypatch):
    def fake_urlopen(url, timeout):
        assert url.endswith("/api/prices/offers/lowest?product_id=7")
        body = {"id": 1, "product_id": 7, "store_id": 2, "price": "4.50", "currency": "EUR"}
        return io.BytesIO(json.dumps(body).encode())

    monkeypatch.setattr(prices_client, "urlopen", fake_urlopen)
    offer = prices_client.get_lowest_offer(7)
    assert offer["price"] == Decimal("4.50")
    assert offer["store_id"] == 2


def test_client_product_without_prices_is_none(monkeypatch):
    def fake_urlopen(url, timeout):
        raise http_error(404, {"detail": "This product has no prices yet"})

    monkeypatch.setattr(prices_client, "urlopen", fake_urlopen)
    assert prices_client.get_lowest_offer(7) is None


@pytest.mark.parametrize(
    "error",
    [
        http_error(404, {"detail": "Not Found"}),  # prices route missing
        http_error(500, {"detail": "boom"}),
        URLError("connection refused"),
    ],
)
def test_client_problems_raise_prices_unavailable(monkeypatch, error):
    def fake_urlopen(url, timeout):
        raise error

    monkeypatch.setattr(prices_client, "urlopen", fake_urlopen)
    with pytest.raises(prices_client.PricesUnavailable):
        prices_client.get_lowest_offer(7)


# ---------- The same query in every database ----------


def test_active_alerts_query_is_valid_in_azure_sql():
    # The tests run on SQLite, which accepts "is_active IS 1". Azure SQL (SQL Server) does not.
    statement = service.active_alerts_query(Session(), user_id=1).statement
    for dialect in (mssql.dialect(), postgresql.dialect(), sqlite.dialect()):
        sql = str(statement.compile(dialect=dialect))
        assert "is_active = " in sql
        assert "is_active IS" not in sql
