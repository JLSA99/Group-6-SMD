"""Each user sees and changes only their own shopping lists.

401 without a token, 403 when the user_id is someone else's.
Ana (user 1) is signed in by the conftest; client.bob is Bob (user 2).
"""

from decimal import Decimal

import pytest

from app.baskets.router import get_prices_lookup, get_stores_lookup
from app.main import app

NEW_LIST = {"user_id": 1, "name": "Christmas gifts", "items": [{"product_id": 10}]}

# Every route of the module: (method, url, query, body).
ROUTES = [
    ("post", "/api/baskets", None, NEW_LIST),
    ("get", "/api/baskets", {"user_id": 1}, None),
    ("get", "/api/baskets/1", {"user_id": 1}, None),
    ("patch", "/api/baskets/1", {"user_id": 1}, {"name": "Gifts"}),
    ("delete", "/api/baskets/1", {"user_id": 1}, None),
    ("get", "/api/baskets/1/cheapest", {"user_id": 1}, None),
    ("delete", "/api/baskets", {"user_id": 1}, None),
    ("post", "/api/baskets/1/items", {"user_id": 1}, {"product_id": 11}),
]


def call(client, method, url, query, body, headers=None):
    kwargs = {"params": query, "headers": headers}
    if body is not None:
        kwargs["json"] = body
    return client.request(method.upper(), url, **kwargs)


@pytest.fixture
def anas_list(client):
    """One list of Ana, with id 1, and fake prices and stores for the cheapest basket."""
    stores = {1: {"name": "A", "shipping_cost": Decimal("5.00"), "free_shipping_threshold": None}}
    app.dependency_overrides[get_prices_lookup] = lambda: lambda pid: {1: Decimal("10.00")}
    app.dependency_overrides[get_stores_lookup] = lambda: lambda: stores
    assert client.post("/api/baskets", json=NEW_LIST).status_code == 201
    yield
    app.dependency_overrides.pop(get_prices_lookup, None)
    app.dependency_overrides.pop(get_stores_lookup, None)


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_no_token_is_401(client, anas_list, method, url, query, body):
    del client.headers["Authorization"]
    assert call(client, method, url, query, body).status_code == 401


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_a_bad_token_is_401(client, anas_list, method, url, query, body):
    bad = {"Authorization": "Bearer not-a-token"}
    assert call(client, method, url, query, body, headers=bad).status_code == 401


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_another_users_data_is_403(client, anas_list, method, url, query, body):
    # Bob signs in and asks for Ana's data (user_id 1).
    assert call(client, method, url, query, body, headers=client.bob).status_code == 403


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_your_own_data_works(client, anas_list, method, url, query, body):
    expected = {"post": 201, "delete": 204}.get(method, 200)
    if url.endswith("/items"):  # adding a product answers with the whole list
        expected = 200
    assert call(client, method, url, query, body).status_code == expected


def test_nothing_changed_after_bob_tried(client, anas_list):
    client.patch(
        "/api/baskets/1", params={"user_id": 1}, json={"name": "Bob's"}, headers=client.bob
    )
    client.delete("/api/baskets/1", params={"user_id": 1}, headers=client.bob)
    shopping_list = client.get("/api/baskets/1", params={"user_id": 1}).json()
    assert shopping_list["name"] == "Christmas gifts"
