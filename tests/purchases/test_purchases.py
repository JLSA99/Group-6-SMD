"""Purchases and budgets through the API, and the summary of a month.

purchases asks prices over HTTP (app/purchases/prices_client.py). The tests replace
that lookup with fake average prices, so nothing touches the network.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.main import app
from app.purchases import prices_client
from app.purchases.router import get_average_price_lookup, get_today

PURCHASE = {
    "user_id": 1,
    "product_id": 10,
    "store_id": 3,
    "price_paid": "899.00",
    "purchased_at": "2026-12-05T10:30:00Z",
}


def use_prices(averages):
    """Fake prices: the average of each product, or no prices for the missing ones."""
    decimals = {product_id: Decimal(average) for product_id, average in averages.items()}
    app.dependency_overrides[get_average_price_lookup] = lambda: decimals.get


@pytest.fixture(autouse=True)
def no_real_prices():
    # Without this a test that forgets to set prices would try to reach the network.
    use_prices({})
    yield
    app.dependency_overrides.pop(get_average_price_lookup, None)


@pytest.fixture(autouse=True)
def fixed_today():
    # The forecast depends on today: the tests run on 10 Dec 2026, day 10 of 31.
    app.dependency_overrides[get_today] = lambda: date(2026, 12, 10)
    yield
    app.dependency_overrides.pop(get_today, None)


def as_owner(client, changes):
    """Bob's token when the data is Bob's (user 2), else the signed-in Ana's."""
    return client.bob if changes.get("user_id") == 2 else None


def add_purchase(client, **changes):
    response = client.post(
        "/api/purchases", json={**PURCHASE, **changes}, headers=as_owner(client, changes)
    )
    assert response.status_code == 201
    return response.json()


# ---------- Create and read purchases ----------


def test_create_purchase(client):
    response = client.post("/api/purchases", json=PURCHASE)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["user_id"] == 1
    assert body["price_paid"] == "899.00"
    assert body["currency"] == "EUR"
    assert body["purchased_at"] == "2026-12-05T10:30:00Z"
    assert body["created_at"].endswith("Z")


def test_purchase_date_defaults_to_now(client):
    data = {key: value for key, value in PURCHASE.items() if key != "purchased_at"}
    body = client.post("/api/purchases", json=data).json()
    assert body["purchased_at"].endswith("Z")


def test_other_time_zones_are_stored_as_utc(client):
    body = add_purchase(client, purchased_at="2026-12-05T12:00:00+02:00")
    assert body["purchased_at"] == "2026-12-05T10:00:00Z"


def test_price_is_read_back_as_a_string_with_two_decimals(client):
    add_purchase(client, price_paid="5")
    [stored] = client.get("/api/purchases", params={"user_id": 1}).json()
    assert stored["price_paid"] == "5.00"


@pytest.mark.parametrize(
    "changes",
    [
        {"price_paid": "0"},
        {"price_paid": "-1.00"},
        {"price_paid": "9.999"},
        {"price_paid": "abc"},
        {"price_paid": "10000000000.00"},
        {"currency": "USD"},
        {"user_id": "x"},
        {"purchased_at": "yesterday"},
    ],
)
def test_invalid_purchase_is_422(client, changes):
    assert client.post("/api/purchases", json={**PURCHASE, **changes}).status_code == 422


@pytest.mark.parametrize("missing", ["user_id", "product_id", "store_id", "price_paid"])
def test_purchase_needs_every_required_field(client, missing):
    data = {key: value for key, value in PURCHASE.items() if key != missing}
    assert client.post("/api/purchases", json=data).status_code == 422


def test_list_is_newest_first_and_only_of_that_user(client):
    add_purchase(client, purchased_at="2026-12-01T00:00:00Z")
    add_purchase(client, purchased_at="2026-12-20T00:00:00Z")
    add_purchase(client, user_id=2)
    mine = client.get("/api/purchases", params={"user_id": 1}).json()
    assert [p["purchased_at"] for p in mine] == ["2026-12-20T00:00:00Z", "2026-12-01T00:00:00Z"]
    assert {p["user_id"] for p in mine} == {1}


def test_list_needs_a_user_id(client):
    assert client.get("/api/purchases").status_code == 422


def test_list_of_a_user_without_purchases_is_empty(client):
    response = client.get("/api/purchases", params={"user_id": 2}, headers=client.bob)
    assert response.json() == []


def test_list_can_filter_by_month(client):
    add_purchase(client, purchased_at="2026-11-30T23:59:59Z")
    add_purchase(client, purchased_at="2026-12-01T00:00:00Z")
    add_purchase(client, purchased_at="2026-12-31T23:59:59Z")
    add_purchase(client, purchased_at="2027-01-01T00:00:00Z")
    december = client.get("/api/purchases", params={"user_id": 1, "month": "2026-12"}).json()
    assert len(december) == 2


@pytest.mark.parametrize(
    "month",
    ["2026-13", "2026-00", "2026-1", "12-2026", "december", "9999-12", "0000-01", "1999-12"],
)
def test_invalid_month_is_422(client, month):
    assert client.get("/api/purchases", params={"user_id": 1, "month": month}).status_code == 422


# ---------- One purchase ----------


def test_read_one_purchase(client):
    created = add_purchase(client)
    response = client.get(f"/api/purchases/{created['id']}", params={"user_id": 1})
    assert response.status_code == 200
    assert response.json() == created


def test_unknown_purchase_is_404(client):
    response = client.get("/api/purchases/99", params={"user_id": 1})
    assert response.status_code == 404
    assert response.json() == {"detail": "Purchase not found"}


def test_a_purchase_of_another_user_is_404(client):
    created = add_purchase(client, user_id=1)
    url = f"/api/purchases/{created['id']}"
    bob = {"params": {"user_id": 2}, "headers": client.bob}
    assert client.get(url, **bob).status_code == 404
    assert client.patch(url, json={"price_paid": "1.00"}, **bob).status_code == 404
    assert client.delete(url, **bob).status_code == 404
    # Nothing changed for the owner.
    assert client.get(url, params={"user_id": 1}).json()["price_paid"] == "899.00"


def test_item_routes_need_a_user_id(client):
    created = add_purchase(client)
    assert client.get(f"/api/purchases/{created['id']}").status_code == 422


def test_update_only_changes_the_fields_sent(client):
    created = add_purchase(client)
    response = client.patch(
        f"/api/purchases/{created['id']}", params={"user_id": 1}, json={"price_paid": "850.50"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["price_paid"] == "850.50"
    assert body["store_id"] == created["store_id"]
    assert body["purchased_at"] == created["purchased_at"]


def test_update_with_an_invalid_price_is_422(client):
    created = add_purchase(client)
    response = client.patch(
        f"/api/purchases/{created['id']}", params={"user_id": 1}, json={"price_paid": "-5"}
    )
    assert response.status_code == 422


def test_delete_purchase(client):
    created = add_purchase(client)
    url = f"/api/purchases/{created['id']}"
    assert client.delete(url, params={"user_id": 1}).status_code == 204
    assert client.get(url, params={"user_id": 1}).status_code == 404


# ---------- Budgets ----------


def add_budget(client, **changes):
    data = {"user_id": 1, "month": "2026-12", "amount": "500.00", **changes}
    response = client.post("/api/purchases/budgets", json=data, headers=as_owner(client, changes))
    assert response.status_code == 201
    return response.json()


def test_create_budget(client):
    body = add_budget(client)
    assert body["id"] == 1
    assert body["month"] == "2026-12"
    assert body["amount"] == "500.00"
    assert body["currency"] == "EUR"
    assert body["created_at"].endswith("Z")


def test_second_budget_for_the_same_month_is_409(client):
    add_budget(client)
    response = client.post(
        "/api/purchases/budgets", json={"user_id": 1, "month": "2026-12", "amount": "100.00"}
    )
    assert response.status_code == 409


def test_same_month_is_fine_for_another_user_or_another_month(client):
    add_budget(client)
    add_budget(client, user_id=2)
    add_budget(client, month="2027-01")


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "-10.00"},
        {"amount": "10.123"},
        {"month": "2026-13"},
        {"month": "2026-12-01"},
        {"month": "12/2026"},
        {"month": "9999-12"},
        {"currency": "usd"},
    ],
)
def test_invalid_budget_is_422(client, changes):
    data = {"user_id": 1, "month": "2026-12", "amount": "500.00", **changes}
    assert client.post("/api/purchases/budgets", json=data).status_code == 422


def test_list_budgets_of_a_user_and_month(client):
    add_budget(client, month="2026-11")
    add_budget(client, month="2026-12")
    add_budget(client, user_id=2)
    mine = client.get("/api/purchases/budgets", params={"user_id": 1}).json()
    assert [b["month"] for b in mine] == ["2026-12", "2026-11"]
    one = client.get("/api/purchases/budgets", params={"user_id": 1, "month": "2026-11"}).json()
    assert [b["month"] for b in one] == ["2026-11"]


def test_update_budget_amount(client):
    created = add_budget(client)
    url = f"/api/purchases/budgets/{created['id']}"
    response = client.patch(url, params={"user_id": 1}, json={"amount": "650.00"})
    assert response.status_code == 200
    assert response.json()["amount"] == "650.00"
    assert response.json()["month"] == "2026-12"


def test_update_budget_with_a_wrong_amount_is_422(client):
    created = add_budget(client)
    url = f"/api/purchases/budgets/{created['id']}"
    assert client.patch(url, params={"user_id": 1}, json={"amount": "0"}).status_code == 422


def test_budget_of_another_user_is_404(client):
    created = add_budget(client, user_id=1)
    url = f"/api/purchases/budgets/{created['id']}"
    bob = {"params": {"user_id": 2}, "headers": client.bob}
    assert client.get(url, **bob).status_code == 404
    assert client.patch(url, json={"amount": "1.00"}, **bob).status_code == 404
    assert client.delete(url, **bob).status_code == 404


def test_unknown_budget_is_404(client):
    response = client.get("/api/purchases/budgets/99", params={"user_id": 1})
    assert response.status_code == 404
    assert response.json() == {"detail": "Budget not found"}


def test_delete_budget_and_set_it_again(client):
    created = add_budget(client)
    url = f"/api/purchases/budgets/{created['id']}"
    assert client.delete(url, params={"user_id": 1}).status_code == 204
    assert client.get(url, params={"user_id": 1}).status_code == 404
    add_budget(client)


# ---------- Summary of a month ----------


def summary(client, user_id=1, month="2026-12"):
    return client.get("/api/purchases/summary", params={"user_id": user_id, "month": month})


def test_summary_of_saved_spent_and_budget(client):
    use_prices({10: "1000.00", 11: "50.00"})
    add_budget(client, amount="1500.00")
    add_purchase(client, product_id=10, price_paid="899.00")
    add_purchase(client, product_id=11, price_paid="45.50")
    response = summary(client)
    assert response.status_code == 200
    assert response.json() == {
        "saved": "105.50",
        "spent": "944.50",
        "budget": "1500.00",
        "currency": "EUR",
        "prices_available": True,
        # 944.50 in 10 days, at that pace for the 31 days of December.
        "forecast": "2927.95",
        "over_budget_forecast": True,
    }


def test_summary_without_purchases_or_budget_is_all_zero(client):
    assert summary(client).json() == {
        "saved": "0.00",
        "spent": "0.00",
        "budget": "0.00",
        "currency": "EUR",
        "prices_available": True,
        "forecast": "0.00",
        "over_budget_forecast": False,
    }


def test_summary_only_counts_the_month_and_the_user(client):
    use_prices({10: "100.00"})
    add_purchase(client, price_paid="90.00", purchased_at="2026-12-10T00:00:00Z")
    add_purchase(client, price_paid="80.00", purchased_at="2026-11-10T00:00:00Z")
    add_purchase(client, price_paid="70.00", user_id=2)
    body = summary(client).json()
    assert body["spent"] == "90.00"
    assert body["saved"] == "10.00"


def test_summary_budget_is_the_one_of_that_month(client):
    add_budget(client, month="2026-11", amount="300.00")
    add_budget(client, month="2026-12", amount="500.00")
    assert summary(client, month="2026-11").json()["budget"] == "300.00"
    assert summary(client, month="2026-12").json()["budget"] == "500.00"
    assert summary(client, month="2027-01").json()["budget"] == "0.00"


def test_buying_above_the_average_gives_a_negative_saving(client):
    use_prices({10: "100.00"})
    add_purchase(client, price_paid="130.00")
    assert summary(client).json()["saved"] == "-30.00"


def test_product_without_prices_counts_as_spent_but_saves_nothing(client):
    use_prices({10: "100.00"})  # product 12 has no prices
    add_purchase(client, product_id=10, price_paid="90.00")
    add_purchase(client, product_id=12, price_paid="40.00")
    body = summary(client).json()
    assert body["spent"] == "130.00"
    assert body["saved"] == "10.00"


def test_summary_when_prices_is_down_still_shows_spent_and_budget(client):
    def prices_down(product_id):
        raise prices_client.PricesUnavailable("connection refused")

    app.dependency_overrides[get_average_price_lookup] = lambda: prices_down
    add_budget(client, amount="500.00")
    add_purchase(client, price_paid="90.00")
    response = summary(client)
    assert response.status_code == 200
    body = response.json()
    assert body["saved"] == "0.00"
    assert body["spent"] == "90.00"
    assert body["budget"] == "500.00"
    assert body["prices_available"] is False


def test_summary_without_purchases_does_not_need_prices(client):
    def prices_down(product_id):
        raise prices_client.PricesUnavailable("connection refused")

    app.dependency_overrides[get_average_price_lookup] = lambda: prices_down
    assert summary(client).json()["prices_available"] is True


def test_summary_needs_user_id_and_a_valid_month(client):
    assert client.get("/api/purchases/summary", params={"month": "2026-12"}).status_code == 422
    assert client.get("/api/purchases/summary", params={"user_id": 1}).status_code == 422
    assert summary(client, month="2026-13").status_code == 422
    assert summary(client, month="9999-12").status_code == 422
    assert summary(client, month="0000-01").status_code == 422


# ---------- Forecast of the month ----------


def test_forecast_under_budget_is_on_track(client):
    add_budget(client, amount="1000.00")
    add_purchase(client, price_paid="100.00")
    body = summary(client).json()
    assert body["forecast"] == "310.00"  # 100 in 10 days -> 310 in 31
    assert body["over_budget_forecast"] is False


def test_forecast_of_a_past_month_is_what_was_spent(client):
    add_budget(client, month="2026-11", amount="50.00")
    add_purchase(client, price_paid="80.00", purchased_at="2026-11-10T00:00:00Z")
    body = summary(client, month="2026-11").json()
    assert body["forecast"] == "80.00"
    assert body["over_budget_forecast"] is True


def test_no_budget_is_never_over_budget(client):
    add_purchase(client, price_paid="5000.00")
    assert summary(client).json()["over_budget_forecast"] is False
