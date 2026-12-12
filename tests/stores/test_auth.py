"""Adding, changing and deleting a store, and bringing in its prices, needs a signed in user
(any user). Reading stores and comparing a basket is public.

Without the login, anyone on the internet could rename or delete a store, or fill the prices
with readings. The conftest signs Sara in.
"""

import pytest

STORE = {"name": "Amazon", "website": "https://www.amazon.es", "shipping_cost": "5.99"}

# The write routes: (method, url, body). Store 1 exists (see the `store` fixture).
WRITES = [
    ("post", "/api/stores", {**STORE, "name": "Fnac"}),
    ("patch", "/api/stores/1", {"shipping_cost": "1.00"}),
    ("delete", "/api/stores/1", None),
    ("post", "/api/stores/1/fetch-prices", None),
]

READS = ["/api/stores", "/api/stores/1", "/api/stores/competitiveness"]


@pytest.fixture
def store(client):
    """Store 1, saved while signed in."""
    assert client.post("/api/stores", json=STORE).status_code == 201


def call(client, method, url, body, headers=None):
    kwargs = {"headers": headers}
    if body is not None:
        kwargs["json"] = body
    return client.request(method.upper(), url, **kwargs)


# Without a token: 401, and the store is still the same.
@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_without_token_is_401_and_changes_nothing(client, store, method, url, body):
    del client.headers["Authorization"]
    assert call(client, method, url, body).status_code == 401
    stores = client.get("/api/stores").json()
    assert [(s["name"], s["shipping_cost"]) for s in stores] == [("Amazon", "5.99")]


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_with_a_bad_token_is_401(client, store, method, url, body):
    bad = {"Authorization": "Bearer not-a-token"}
    assert call(client, method, url, body, headers=bad).status_code == 401


# Stores are shared data, not personal: Bob may change a store Sara added.
@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_works_for_any_signed_in_user(client, store, method, url, body):
    bob = {"email": "bob@example.com", "name": "Bob", "password": "secret123"}
    token = client.post("/api/users", json=bob).json()["token"]
    response = call(client, method, url, body, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code in (200, 201, 204)


@pytest.mark.parametrize("url", READS)
def test_reading_stores_needs_no_token(client, store, url):
    del client.headers["Authorization"]
    assert client.get(url).status_code == 200


def test_basket_cost_needs_no_token(client, store):
    # Adding a product needs a login (products module), so we add it before signing out.
    client.post("/api/products", json={"name": "Phone"})
    del client.headers["Authorization"]
    response = client.post("/api/stores/basket-cost", json={"items": [{"product_id": 1}]})
    assert response.status_code == 200
