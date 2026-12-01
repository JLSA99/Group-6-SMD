# Step 1: Import the tools we need for the tests.
# Decimal stores exact numbers like 7.20. pytest runs our tests.
# ValidationError is the error we get when data breaks one of our rules.
# SessionLocal opens a conversation with the database.
# Store is the stores table, and StoreCreate is the form of a new store the API accepts.
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.database import SessionLocal
from app.stores.models import Store
from app.stores.schemas import StoreCreate


# ---------- Database: saving a store ----------
# Step 2: Check that a store is saved with the right prices.
# "client" makes sure the test starts with empty tables.
# We make a store without a country, save it and read it back.
# Then we check that it got number 1, the country "ES" by itself,
# the exact price 7.20, and a created date.
def test_store_is_saved_with_exact_money(client):
    db = SessionLocal()
    store = Store(
        name="Mercadona",
        website="https://www.mercadona.es",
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
    store = StoreCreate(name="Lidl", website="https://www.lidl.es")
    assert store.country == "ES"
    assert store.shipping_cost == Decimal("0.00")
    assert store.free_shipping_threshold is None


# Step 4: Check that a website without "http" is refused, like "lidl.es".
def test_website_must_start_with_http():
    with pytest.raises(ValidationError):
        StoreCreate(name="Lidl", website="lidl.es")


# Step 5: Check that the country must be two capital letters, so "spain" is refused.
def test_country_must_be_two_capital_letters():
    with pytest.raises(ValidationError):
        StoreCreate(name="Lidl", website="https://www.lidl.es", country="spain")


# Step 6: Check that a delivery price below zero (-1)
# or with more than 2 decimals (1.999) is refused.
def test_shipping_cost_cannot_be_negative_or_have_three_decimals():
    with pytest.raises(ValidationError):
        StoreCreate(name="Lidl", website="https://www.lidl.es", shipping_cost="-1")
    with pytest.raises(ValidationError):
        StoreCreate(name="Lidl", website="https://www.lidl.es", shipping_cost="1.999")


# ---------- API: /api/stores ----------

NEW_STORE = {
    "name": "Carrefour",
    "website": "https://www.carrefour.es",
    "shipping_cost": "5.99",
    "free_shipping_threshold": "50.00",
}


def create_store(client, **changes):
    response = client.post("/api/stores", json={**NEW_STORE, **changes})
    assert response.status_code == 201
    return response.json()


def test_create_store_returns_it_with_money_as_text(client):
    store = create_store(client)
    assert store["id"] == 1
    assert store["name"] == "Carrefour"
    assert store["shipping_cost"] == "5.99"
    assert store["country"] == "ES"


def test_two_stores_cannot_have_the_same_name(client):
    create_store(client)
    response = client.post("/api/stores", json=NEW_STORE)
    assert response.status_code == 409


def test_list_stores_is_sorted_by_name(client):
    create_store(client, name="Lidl")
    create_store(client, name="Carrefour")
    names = [store["name"] for store in client.get("/api/stores").json()]
    assert names == ["Carrefour", "Lidl"]


def test_read_one_store_and_missing_store(client):
    create_store(client)
    assert client.get("/api/stores/1").json()["website"] == "https://www.carrefour.es"
    assert client.get("/api/stores/99").status_code == 404


def test_update_changes_only_what_was_sent(client):
    create_store(client)
    response = client.patch("/api/stores/1", json={"shipping_cost": "3.50"})
    assert response.status_code == 200
    store = response.json()
    assert store["shipping_cost"] == "3.50"
    assert store["name"] == "Carrefour"


def test_update_cannot_take_the_name_of_another_store(client):
    create_store(client, name="Lidl")
    create_store(client, name="Carrefour")
    response = client.patch("/api/stores/2", json={"name": "Lidl"})
    assert response.status_code == 409


def test_delete_store(client):
    create_store(client)
    assert client.delete("/api/stores/1").status_code == 204
    assert client.get("/api/stores/1").status_code == 404
    assert client.delete("/api/stores/1").status_code == 404
