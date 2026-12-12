"""Tests of the cheapest basket: one store vs. split across stores, with shipping.

In the app, baskets asks prices and stores over HTTP (app/baskets/clients.py).
In the tests we replace those two lookups with fake data, so nothing touches the network.
"""

from decimal import Decimal

import pytest

from app.baskets import clients
from app.baskets.router import get_prices_lookup, get_stores_lookup
from app.baskets.service import cheapest_basket
from app.main import app

D = Decimal

# Two stores: A ships for 5.00 (free from 50.00), B ships for 3.00 (never free).
STORES = {
    1: {"name": "A", "shipping_cost": D("5.00"), "free_shipping_threshold": D("50.00")},
    2: {"name": "B", "shipping_cost": D("3.00"), "free_shipping_threshold": None},
}


# ---------- The calculation alone ----------


def test_one_store_wins_when_splitting_costs_more_in_shipping():
    # Product 10: A 30.00, B 20.00. Product 11: A 25.00, B 28.00.
    prices = {10: {1: D("30.00"), 2: D("20.00")}, 11: {1: D("25.00"), 2: D("28.00")}}
    result = cheapest_basket([(10, 1), (11, 1)], prices, STORES)

    # All in A: 55.00, free shipping. All in B: 48.00 + 3.00 = 51.00 -> B is the best store.
    assert result["one_store"]["store_name"] == "B"
    assert result["one_store"]["total"] == D("51.00")
    # Split: 10 in B (20.00 + 3.00), 11 in A (25.00 + 5.00, under 50) = 53.00.
    assert result["split"]["total"] == D("53.00")
    assert result["split"]["shipping"] == D("8.00")
    assert result["best"] == "one_store"
    assert result["savings"] == D("2.00")


def test_split_wins_when_each_store_is_much_cheaper_for_one_product():
    # Product 10: A 40.00, B 10.00. Product 11: A 15.00, B 45.00.
    prices = {10: {1: D("40.00"), 2: D("10.00")}, 11: {1: D("15.00"), 2: D("45.00")}}
    result = cheapest_basket([(10, 1), (11, 1)], prices, STORES)

    # All in A: 55.00, free shipping (over 50). All in B: 55.00 + 3.00 = 58.00.
    assert result["one_store"]["store_name"] == "A"
    assert result["one_store"]["shipping"] == D("0.00")
    assert result["one_store"]["total"] == D("55.00")
    # Split: 10 in B (10.00 + 3.00), 11 in A (15.00 + 5.00) = 33.00.
    assert [s["product_ids"] for s in result["split"]["stores"]] == [[11], [10]]
    assert result["split"]["total"] == D("33.00")
    assert result["best"] == "split"
    assert result["savings"] == D("22.00")


def test_split_does_not_add_a_store_whose_shipping_eats_the_saving():
    # The bug: each product went to its cheapest store, even when that store's shipping
    # cost more than it saved. Three stores, all ship for 5.00, never free.
    stores = {
        1: {"name": "A", "shipping_cost": D("5.00"), "free_shipping_threshold": None},
        2: {"name": "B", "shipping_cost": D("5.00"), "free_shipping_threshold": None},
        3: {"name": "C", "shipping_cost": D("5.00"), "free_shipping_threshold": None},
    }
    # Product 10 only in A, product 11 only in B. Product 12: C 9.99, A 10.20.
    prices = {
        10: {1: D("10.00")},
        11: {2: D("10.00")},
        12: {3: D("9.99"), 1: D("10.20")},
    }
    result = cheapest_basket([(10, 1), (11, 1), (12, 1)], prices, stores)

    # Cheapest store for each product would use A, B and C: 29.99 + 15.00 = 44.99.
    # Buying 12 in A too saves C's shipping: 30.20 + 10.00 = 40.20, with 2 stores.
    assert [s["store_name"] for s in result["split"]["stores"]] == ["A", "B"]
    assert result["split"]["total"] == D("40.20")
    assert result["one_store"] is None
    assert result["best"] == "split"


def test_split_with_free_shipping_in_one_store():
    # A ships free from 50.00. Buying the cheap extra product in A keeps it free there.
    stores = {
        1: {"name": "A", "shipping_cost": D("5.00"), "free_shipping_threshold": D("50.00")},
        2: {"name": "B", "shipping_cost": D("4.00"), "free_shipping_threshold": None},
        3: {"name": "C", "shipping_cost": D("4.00"), "free_shipping_threshold": None},
    }
    prices = {10: {1: D("50.00")}, 11: {2: D("10.00")}, 12: {3: D("1.00"), 2: D("1.50")}}
    result = cheapest_basket([(10, 1), (11, 1), (12, 1)], prices, stores)
    # A (50.00, free) + B (11.50 + 4.00) = 65.50, instead of A + B + C = 69.00.
    assert result["split"]["total"] == D("65.50")
    assert len(result["split"]["stores"]) == 2


def test_quantity_multiplies_the_price():
    prices = {10: {2: D("10.00")}}
    result = cheapest_basket([(10, 3)], prices, STORES)
    assert result["one_store"]["subtotal"] == D("30.00")
    assert result["one_store"]["total"] == D("33.00")


def test_only_stores_with_every_product_count_for_one_store():
    # B does not sell product 11, so only A can sell the whole list.
    prices = {10: {1: D("30.00"), 2: D("1.00")}, 11: {1: D("25.00")}}
    result = cheapest_basket([(10, 1), (11, 1)], prices, STORES)
    assert result["one_store"]["store_name"] == "A"


def test_no_store_has_everything_so_only_split_is_possible():
    prices = {10: {1: D("30.00")}, 11: {2: D("20.00")}}
    result = cheapest_basket([(10, 1), (11, 1)], prices, STORES)
    assert result["one_store"] is None
    assert result["best"] == "split"
    assert result["split"]["total"] == D("58.00")  # 30 + 5 and 20 + 3
    assert result["savings"] == D("0.00")


def test_a_product_nobody_sells_is_left_out():
    prices = {10: {1: D("60.00")}}
    result = cheapest_basket([(10, 1), (99, 1)], prices, STORES)
    assert result["unavailable_product_ids"] == [99]
    assert result["one_store"]["total"] == D("60.00")


def test_nothing_available_gives_no_option():
    result = cheapest_basket([(99, 1)], {}, STORES)
    assert result["one_store"] is None
    assert result["split"] is None
    assert result["best"] is None


# ---------- Through the API ----------


@pytest.fixture
def fake_data():
    prices = {10: {1: D("30.00"), 2: D("20.00")}, 11: {1: D("25.00"), 2: D("28.00")}}
    app.dependency_overrides[get_prices_lookup] = lambda: lambda pid: prices.get(pid, {})
    app.dependency_overrides[get_stores_lookup] = lambda: lambda: STORES
    yield
    app.dependency_overrides.pop(get_prices_lookup, None)
    app.dependency_overrides.pop(get_stores_lookup, None)


def test_cheapest_endpoint(client, fake_data):
    new = {"user_id": 1, "name": "Gifts", "items": [{"product_id": 10}, {"product_id": 11}]}
    list_id = client.post("/api/baskets", json=new).json()["id"]

    response = client.get(f"/api/baskets/{list_id}/cheapest?user_id=1")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Gifts"
    assert body["best"] == "one_store"
    assert body["one_store"]["store_name"] == "B"
    assert body["one_store"]["total"] == "51.00"  # money comes back as a string
    assert body["split"]["total"] == "53.00"
    assert body["savings"] == "2.00"


def test_cheapest_of_an_empty_list(client, fake_data):
    list_id = client.post("/api/baskets", json={"user_id": 1, "name": "Empty"}).json()["id"]
    body = client.get(f"/api/baskets/{list_id}/cheapest?user_id=1").json()
    assert body["best"] is None


def test_cheapest_of_another_users_list_is_not_found(client, fake_data):
    list_id = client.post("/api/baskets", json={"user_id": 1, "name": "Mine"}).json()["id"]
    url = f"/api/baskets/{list_id}/cheapest?user_id=2"
    assert client.get(url, headers=client.bob).status_code == 404


def test_cheapest_when_prices_are_down_is_503(client):
    def prices_down(product_id):
        raise clients.DataUnavailable("connection refused")

    app.dependency_overrides[get_prices_lookup] = lambda: prices_down
    app.dependency_overrides[get_stores_lookup] = lambda: lambda: STORES
    try:
        new = {"user_id": 1, "name": "Gifts", "items": [{"product_id": 10}]}
        list_id = client.post("/api/baskets", json=new).json()["id"]
        response = client.get(f"/api/baskets/{list_id}/cheapest?user_id=1")
        assert response.status_code == 503
    finally:
        app.dependency_overrides.pop(get_prices_lookup, None)
        app.dependency_overrides.pop(get_stores_lookup, None)
