# Step 1: Import the tools we need for the tests.
# Decimal stores exact numbers like 7.20. pytest runs our tests.
# ValidationError is the error we get when data breaks one of our rules.
# SessionLocal opens a conversation with the database.
# Store is the stores table, and StoreCreate is the form of a new store the API accepts.
import io
import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app import config
from app.database import SessionLocal
from app.stores import connector
from app.stores.connector import read_sample_prices
from app.stores.models import Store
from app.stores.schemas import StoreCreate


# Database: saving a store
# Step 2: Check that a store is saved with the right prices.
# "client" makes sure the test starts with empty tables.
# We make a store without a country, save it and read it back.
# Then we check that it got number 1, the country "ES" by itself,
# the exact price 7.20, and a created date.
def test_store_is_saved_with_exact_money(client):
    db = SessionLocal()
    store = Store(
        name="MediaMarkt",
        website="https://www.mediamarkt.es",
        shipping_cost=Decimal("7.20"),
        free_shipping_threshold=Decimal("60.00"),
    )
    db.add(store)
    db.commit()
    db.refresh(store)

    assert store.id == 1
    assert store.country == "ES"
    assert store.shipping_cost == Decimal("7.20")
    assert store.created_at is not None
    db.close()


# Schemas: what the API accepts
# Step 3: Check the values a new store gets when we don't give them.
# We only give a name and a website. The country should be "ES",
# delivery should cost 0.00, and there should be no free delivery limit.
def test_new_store_gets_spain_and_free_delivery_by_default():
    store = StoreCreate(name="Fnac", website="https://www.fnac.es")
    assert store.country == "ES"
    assert store.shipping_cost == Decimal("0.00")
    assert store.free_shipping_threshold is None


# Step 4: Check that a website without "http" is refused, like "fnac.es".
def test_website_must_start_with_http():
    with pytest.raises(ValidationError):
        StoreCreate(name="Fnac", website="fnac.es")


# Step 5: Check that the country must be two capital letters, so "spain" is refused.
def test_country_must_be_two_capital_letters():
    with pytest.raises(ValidationError):
        StoreCreate(name="Fnac", website="https://www.fnac.es", country="spain")


# Step 6: Check that a delivery price below zero (-1)
# or with more than 2 decimals (1.999) is refused.
def test_shipping_cost_cannot_be_negative_or_have_three_decimals():
    with pytest.raises(ValidationError):
        StoreCreate(name="Fnac", website="https://www.fnac.es", shipping_cost="-1")
    with pytest.raises(ValidationError):
        StoreCreate(name="Fnac", website="https://www.fnac.es", shipping_cost="1.999")


# API: /api/stores
# These tests call our API like a real user would, and check the answer.
# Each answer has a status code: a number that says how it went.
# 200 means OK, 201 means created, 204 means deleted,
# 404 means not found, and 409 means it clashes with something that already exists.

# Step 7: The example store we use in the API tests.
NEW_STORE = {
    "name": "Amazon",
    "website": "https://www.amazon.es",
    "shipping_cost": "5.99",
    "free_shipping_threshold": "50.00",
}


# Step 8: A helper that adds a store through the API.
# We can change some values, for example create_store(client, name="Fnac").
# It checks that the store was created (201) and gives back what the API answered.
def create_store(client, **changes):
    response = client.post("/api/stores", json={**NEW_STORE, **changes})
    assert response.status_code == 201
    return response.json()


# Step 9: Check that a new store comes back with its number, its values and "ES",
# and that prices come back as text like "5.99", so they stay exact.
def test_create_store_returns_it_with_money_as_text(client):
    store = create_store(client)
    assert store["id"] == 1
    assert store["name"] == "Amazon"
    assert store["shipping_cost"] == "5.99"
    assert store["country"] == "ES"


# Step 10: Check that adding a second store with the same name is refused (409).
def test_two_stores_cannot_have_the_same_name(client):
    create_store(client)
    response = client.post("/api/stores", json=NEW_STORE)
    assert response.status_code == 409


# Step 11: Check that the list of stores is sorted from A to Z,
# even when Fnac was added before Amazon.
def test_list_stores_is_sorted_by_name(client):
    create_store(client, name="Fnac")
    create_store(client, name="Amazon")
    names = [store["name"] for store in client.get("/api/stores").json()]
    assert names == ["Amazon", "Fnac"]


# Step 12: Check that we can read store 1,
# and that asking for store 99, which doesn't exist, gives "not found" (404).
def test_read_one_store_and_missing_store(client):
    create_store(client)
    assert client.get("/api/stores/1").json()["website"] == "https://www.amazon.es"
    assert client.get("/api/stores/99").status_code == 404


# Step 13: Check that changing a store only changes what we sent.
# We only send a new delivery price, so the name must stay "Amazon".
def test_update_changes_only_what_was_sent(client):
    create_store(client)
    response = client.patch("/api/stores/1", json={"shipping_cost": "3.50"})
    assert response.status_code == 200
    store = response.json()
    assert store["shipping_cost"] == "3.50"
    assert store["name"] == "Amazon"


# Step 14: Check that a store can't be renamed to the name of another store (409).
def test_update_cannot_take_the_name_of_another_store(client):
    create_store(client, name="Fnac")
    create_store(client, name="Amazon")
    response = client.patch("/api/stores/2", json={"name": "Fnac"})
    assert response.status_code == 409


# Step 15: Check that deleting a store works (204),
# that it can't be found anymore (404), and that deleting it again gives 404 too.
def test_delete_store(client):
    create_store(client)
    assert client.delete("/api/stores/1").status_code == 204
    assert client.get("/api/stores/1").status_code == 404
    assert client.delete("/api/stores/1").status_code == 404


# Step 15b: Check that a store that still has prices is not deleted (409),
# so no price is left pointing to a store that is gone.
def test_store_with_prices_is_not_deleted(client):
    create_store(client)
    sign_in_for_prices(client)
    client.post("/api/prices/offers", json={"store_id": 1, "product_id": 1, "price": "1.00"})
    assert client.delete("/api/stores/1").status_code == 409
    assert client.get("/api/stores/1").status_code == 200


# Step 15c: Check the stricter rules: a name made only of spaces and a website
# without an address are refused (422), and "amazon" clashes with "Amazon" (409).
def test_names_and_websites_are_checked(client):
    assert client.post("/api/stores", json={**NEW_STORE, "name": "   "}).status_code == 422
    assert client.post("/api/stores", json={**NEW_STORE, "website": "https://"}).status_code == 422
    create_store(client, name=" Amazon ")
    assert client.get("/api/stores/1").json()["name"] == "Amazon"
    assert client.post("/api/stores", json={**NEW_STORE, "name": "amazon"}).status_code == 409


# Adding a price needs a signed-in user (prices module). If the test is not signed in yet,
# sign up a user for it and keep its token on the client.
def sign_in_for_prices(client):
    if "Authorization" in client.headers:
        return
    user = {"email": "prices-tester@example.com", "name": "Tester", "password": "secret123"}
    response = client.post("/api/users", json=user)
    assert response.status_code == 201
    client.headers["Authorization"] = f"Bearer {response.json()['token']}"


# Adding a product needs a signed-in user (products module), so the tests that add
# products through the products API sign in first, the same way as for prices.
sign_in_for_products = sign_in_for_prices


# Calculated result: share of best prices
# Step 16: A helper that saves the price of one product in one store through the API,
# and checks that it was created (201).
def add_price(client, store_id, product_id, price):
    sign_in_for_prices(client)
    offer = {"store_id": store_id, "product_id": product_id, "price": price}
    response = client.post("/api/prices/offers", json=offer)
    assert response.status_code == 201


# Step 17: Check that we count how often each store is the cheapest.
# Fnac is cheapest for 2 of its 3 products (one of them is a tie),
# so it should have 66.7 percent.
def test_competitiveness_counts_how_often_a_store_is_cheapest(client):
    create_store(client, name="Fnac")
    create_store(client, name="Amazon")
    # Product 1: Fnac is cheaper. Product 2: Amazon is cheaper.
    # Product 3: same price, so both count as best.
    add_price(client, store_id=1, product_id=1, price="1.00")
    add_price(client, store_id=2, product_id=1, price="1.50")
    add_price(client, store_id=1, product_id=2, price="3.00")
    add_price(client, store_id=2, product_id=2, price="2.00")
    add_price(client, store_id=1, product_id=3, price="5.00")
    add_price(client, store_id=2, product_id=3, price="5.00")

    response = client.get("/api/stores/competitiveness")
    assert response.status_code == 200
    rows = {row["name"]: row for row in response.json()}
    assert rows["Fnac"]["products_compared"] == 3
    assert rows["Fnac"]["best_price_count"] == 2
    assert rows["Fnac"]["share_percent"] == "66.7"


# Step 18: Check that only the newest price of each store counts.
# Fnac's newest price is higher, so Amazon is first with 100 percent.
def test_competitiveness_uses_only_the_latest_price(client):
    create_store(client, name="Fnac")
    create_store(client, name="Amazon")
    # Fnac was cheaper before, but its newest price is higher.
    add_price(client, store_id=1, product_id=1, price="1.00")
    add_price(client, store_id=2, product_id=1, price="1.50")
    add_price(client, store_id=1, product_id=1, price="2.00")

    rows = client.get("/api/stores/competitiveness").json()
    assert rows[0]["name"] == "Amazon"
    assert rows[0]["share_percent"] == "100.0"


# Step 19: Check that a store with no prices still shows up in the list, with 0 percent.
def test_store_without_prices_has_zero_share(client):
    create_store(client, name="Fnac")
    rows = client.get("/api/stores/competitiveness").json()
    assert rows == [
        {
            "store_id": 1,
            "name": "Fnac",
            "products_compared": 0,
            "best_price_count": 0,
            "share_percent": "0.0",
        }
    ]


# Sample price connector
# Step 20: Check that every price in the sample file is correct:
# the barcode has 13 digits and the price is a number above 0 with 2 decimals.
# And check that a store that is not in the file gives back an empty list.
def test_every_sample_price_is_valid():
    for store_name in ["Amazon", "MediaMarkt", "PcComponentes", "El Corte Inglés", "Fnac"]:
        rows = read_sample_prices(store_name)
        assert len(rows) > 0
        for row in rows:
            assert len(row["ean"]) == 13 and row["ean"].isdigit()
            price = Decimal(row["price"])
            assert price > 0
            assert price == price.quantize(Decimal("0.01"))
    assert read_sample_prices("Unknown shop") == []


# Step 21: Check that bringing in a store's prices saves the products we know
# and skips the ones we don't.
# monkeypatch swaps the connector for a fake one, only during this test, so the test
# does not depend on what is in the sample file.
# We only add the product with barcode 1111111111111, so 2222222222222 is skipped.
def test_fetch_prices_saves_known_products(client, monkeypatch):
    fake_rows = [
        {"ean": "1111111111111", "price": "10.00"},
        {"ean": "2222222222222", "price": "5.00"},
    ]
    monkeypatch.setattr(connector, "read_sample_prices", lambda store_name: fake_rows)
    create_store(client, name="Amazon")
    sign_in_for_products(client)
    client.post("/api/products", json={"name": "Phone", "ean": "1111111111111"})

    response = client.post("/api/stores/1/fetch-prices")
    assert response.status_code == 200
    assert response.json() == {"store_id": 1, "prices_saved": 1, "skipped_eans": ["2222222222222"]}
    # The prices module now has the phone at 10.00 in store 1.
    offers = client.get("/api/prices/offers", params={"product_id": 1}).json()
    assert offers[0]["price"] == "10.00"
    assert offers[0]["store_id"] == 1


# Step 21b: Check that bringing in the same prices again saves nothing new,
# so the price history has no repeated points.
def test_fetch_prices_twice_does_not_repeat(client, monkeypatch):
    fake_rows = [{"ean": "1111111111111", "price": "10.00"}]
    monkeypatch.setattr(connector, "read_sample_prices", lambda store_name: fake_rows)
    create_store(client, name="Amazon")
    sign_in_for_products(client)
    client.post("/api/products", json={"name": "Phone", "ean": "1111111111111"})

    assert client.post("/api/stores/1/fetch-prices").json()["prices_saved"] == 1
    assert client.post("/api/stores/1/fetch-prices").json()["prices_saved"] == 0


# Step 22: Check that bringing in prices for a store that does not exist gives 404.
def test_fetch_prices_of_missing_store(client):
    response = client.post("/api/stores/99/fetch-prices")
    assert response.status_code == 404


# Live eBay prices
# Step 23: A fake eBay, so the tests never use the internet or real keys.
# It answers the pass request with a token, and a search with two offers:
# one in dollars (skipped) and the cheapest one in euros.
# io.BytesIO makes our text look like an answer from a website.
EBAY_SEARCH_ANSWER = {
    "itemSummaries": [
        {"price": {"value": "900.00", "currency": "USD"}, "itemWebUrl": "https://ebay.us/1"},
        {"price": {"value": "949.5", "currency": "EUR"}, "itemWebUrl": "https://ebay.es/2"},
    ]
}


def fake_ebay(request, timeout):
    if request.full_url == connector.EBAY_TOKEN_URL:
        return io.BytesIO(json.dumps({"access_token": "test-token"}).encode())
    return io.BytesIO(json.dumps(EBAY_SEARCH_ANSWER).encode())


# Step 24: A helper that gives the tests fake keys and the fake eBay.
# monkeypatch changes them only during one test, and puts the real ones back after.
def use_fake_ebay(monkeypatch):
    monkeypatch.setattr(config, "EBAY_CLIENT_ID", "test-id")
    monkeypatch.setattr(config, "EBAY_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(connector, "urlopen", fake_ebay)


# Step 25: Check that without keys we get our own clear error, and never call eBay.
def test_ebay_without_keys(monkeypatch):
    monkeypatch.setattr(config, "EBAY_CLIENT_ID", "")
    with pytest.raises(connector.LivePricesUnavailable):
        connector.read_ebay_prices(["0195950643701"])


# Step 26: Check that we keep the cheapest offer in euros, with 2 decimals and its link.
def test_ebay_keeps_the_cheapest_offer_in_euros(monkeypatch):
    use_fake_ebay(monkeypatch)
    rows = connector.read_ebay_prices(["0195950643701"])
    assert rows == [{"ean": "0195950643701", "price": "949.50", "url": "https://ebay.es/2"}]


# Step 27: Check the route with source=ebay: it saves the eBay price in the eBay store,
# it refuses another store (400), and it answers 503 when eBay can't be used.
def test_fetch_prices_from_ebay(client, monkeypatch):
    use_fake_ebay(monkeypatch)
    create_store(client, name="eBay", website="https://www.ebay.es")
    create_store(client, name="Amazon", website="https://www.amazon.es")
    sign_in_for_products(client)
    client.post("/api/products", json={"name": "iPhone 17", "ean": "0195950643701"})

    response = client.post("/api/stores/1/fetch-prices", params={"source": "ebay"})
    assert response.json()["prices_saved"] == 1
    other_store = client.post("/api/stores/2/fetch-prices", params={"source": "ebay"})
    assert other_store.status_code == 400

    monkeypatch.setattr(config, "EBAY_CLIENT_ID", "")
    no_keys = client.post("/api/stores/1/fetch-prices", params={"source": "ebay"})
    assert no_keys.status_code == 503


# Step 27a: Check that if the search of one barcode fails, we still get the others.
def test_ebay_skips_a_failed_search(monkeypatch):
    use_fake_ebay(monkeypatch)

    def one_search_fails(request, timeout):
        if "gtin=2222222222222" in request.full_url:
            raise TimeoutError("eBay took too long")
        return fake_ebay(request, timeout)

    monkeypatch.setattr(connector, "urlopen", one_search_fails)
    rows = connector.read_ebay_prices(["2222222222222", "0195950643701"])
    assert [row["ean"] for row in rows] == ["0195950643701"]


# Calculated result: total cost of a basket in each store
# Step 27b: A helper that adds products 1, 2, ... through the products API,
# because the basket only accepts products that exist.
def add_products(client, count):
    sign_in_for_products(client)
    for number in range(1, count + 1):
        client.post("/api/products", json={"name": f"Product {number}"})


# Step 28: Check that delivery is added when the basket is below the free shipping amount.
# Amazon (from Step 7) charges 5.99 and is free from 50.00.
# 2 x 10.00 = 20.00, so the total is 20.00 + 5.99 = 25.99.
def test_basket_cost_adds_shipping_below_the_threshold(client):
    create_store(client)
    add_products(client, 1)
    add_price(client, store_id=1, product_id=1, price="10.00")

    basket = {"items": [{"product_id": 1, "quantity": 2}]}
    response = client.post("/api/stores/basket-cost", json=basket)
    assert response.status_code == 200
    row = response.json()[0]
    assert row["subtotal"] == "20.00"
    assert row["shipping"] == "5.99"
    assert row["total"] == "25.99"
    assert row["has_all_products"] is True


# Step 29: Check that delivery is free when the basket reaches exactly 50.00.
def test_basket_cost_is_free_shipping_from_the_threshold(client):
    create_store(client)
    add_products(client, 1)
    add_price(client, store_id=1, product_id=1, price="25.00")

    basket = {"items": [{"product_id": 1, "quantity": 2}]}
    row = client.post("/api/stores/basket-cost", json=basket).json()[0]
    assert row["shipping"] == "0.00"
    assert row["total"] == "50.00"


# Step 30: Check that a store that does not sell every product goes last,
# even if it is cheaper, and that it says which product is missing.
def test_store_missing_a_product_goes_last(client):
    create_store(client, name="Fnac", shipping_cost="0.00")
    create_store(client, name="Amazon")
    add_products(client, 2)
    # Fnac only sells product 1. Amazon sells both.
    add_price(client, store_id=1, product_id=1, price="1.00")
    add_price(client, store_id=2, product_id=1, price="2.00")
    add_price(client, store_id=2, product_id=2, price="3.00")

    basket = {"items": [{"product_id": 1}, {"product_id": 2}]}
    rows = client.post("/api/stores/basket-cost", json=basket).json()
    assert [row["name"] for row in rows] == ["Amazon", "Fnac"]
    assert rows[1]["has_all_products"] is False
    assert rows[1]["missing_product_ids"] == [2]


# Step 31: Check that an empty basket is refused (422).
def test_empty_basket_is_refused(client):
    response = client.post("/api/stores/basket-cost", json={"items": []})
    assert response.status_code == 422


# Step 32: Check that a product that does not exist gives 404.
def test_basket_with_unknown_product(client):
    create_store(client)
    response = client.post("/api/stores/basket-cost", json={"items": [{"product_id": 999}]})
    assert response.status_code == 404


# Step 33: Check that the same product sent twice is joined: 1 + 2 = 3 x 10.00 = 30.00.
def test_basket_joins_repeated_products(client):
    create_store(client)
    add_products(client, 1)
    add_price(client, store_id=1, product_id=1, price="10.00")

    basket = {"items": [{"product_id": 1, "quantity": 1}, {"product_id": 1, "quantity": 2}]}
    row = client.post("/api/stores/basket-cost", json=basket).json()[0]
    assert row["subtotal"] == "30.00"


# Step 34: Check that a store that sells nothing of the basket goes last,
# below a store that sells part of it, even though its total is 0.00.
def test_store_with_nothing_goes_last(client):
    create_store(client, name="Fnac", shipping_cost="0.00")
    create_store(client, name="Amazon", shipping_cost="0.00")
    add_products(client, 2)
    # Fnac sells product 1 only. Amazon sells nothing.
    add_price(client, store_id=1, product_id=1, price="5.00")

    basket = {"items": [{"product_id": 1}, {"product_id": 2}]}
    rows = client.post("/api/stores/basket-cost", json=basket).json()
    assert [row["name"] for row in rows] == ["Fnac", "Amazon"]


# Step 35: Check that a store with a missing product has no total (None), so its price for
# fewer products never looks cheaper than a store that sells the whole basket.
# Its subtotal still shows the price of what it does sell.
def test_store_missing_a_product_has_no_total(client):
    create_store(client, name="Fnac", shipping_cost="0.00")
    create_store(client, name="Amazon")
    add_products(client, 2)
    add_price(client, store_id=1, product_id=1, price="1.00")
    add_price(client, store_id=2, product_id=1, price="2.00")
    add_price(client, store_id=2, product_id=2, price="3.00")

    basket = {"items": [{"product_id": 1}, {"product_id": 2}]}
    amazon, fnac = client.post("/api/stores/basket-cost", json=basket).json()
    assert amazon["total"] == "10.99"
    assert fnac["total"] is None
    assert fnac["subtotal"] == "1.00"


# Step 36: Check that a store that sells nothing of the basket charges no delivery,
# because nobody would order there.
def test_store_with_nothing_charges_no_shipping(client):
    create_store(client, name="Amazon")
    add_products(client, 1)

    basket = {"items": [{"product_id": 1}]}
    row = client.post("/api/stores/basket-cost", json=basket).json()[0]
    assert row["shipping"] == "0.00"
    assert row["total"] is None
