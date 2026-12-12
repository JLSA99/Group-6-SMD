"""Adding, correcting and deleting a price needs a signed-in user (any user); reading is public.

Without the login, anyone on the internet could post a fake low price, which would set off
everyone's alerts and change everyone's savings. The conftest signs Ana in.
"""

import pytest

OFFER = {"product_id": 1, "store_id": 1, "price": "9.99"}

# The write routes: (method, url, body). Offer 1 exists (see the `offer` fixture).
WRITES = [
    ("post", "/api/prices/offers", OFFER),
    ("patch", "/api/prices/offers/1", {"price": "1.00"}),
    ("delete", "/api/prices/offers/1", None),
]

READS = [
    "/api/prices/offers?product_id=1",
    "/api/prices/offers/lowest?product_id=1",
    "/api/prices/offers/stats?product_id=1",
    "/api/prices/offers/1",
]


@pytest.fixture
def offer(client):
    """Offer 1, saved while signed in."""
    assert client.post("/api/prices/offers", json=OFFER).status_code == 201


def call(client, method, url, body, headers=None):
    kwargs = {"headers": headers}
    if body is not None:
        kwargs["json"] = body
    return client.request(method.upper(), url, **kwargs)


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_without_token_is_401_and_changes_nothing(client, offer, method, url, body):
    del client.headers["Authorization"]
    assert call(client, method, url, body).status_code == 401
    offers = client.get("/api/prices/offers?product_id=1").json()
    assert [o["price"] for o in offers] == ["9.99"]


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_with_a_bad_token_is_401(client, offer, method, url, body):
    bad = {"Authorization": "Bearer not-a-token"}
    assert call(client, method, url, body, headers=bad).status_code == 401


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_works_for_any_signed_in_user(client, offer, method, url, body):
    # Prices are shared data, not personal: Bob may correct a price Ana added.
    bob = {"email": "bob@example.com", "name": "Bob", "password": "secret123"}
    token = client.post("/api/users", json=bob).json()["token"]
    response = call(client, method, url, body, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code in (200, 201, 204)


@pytest.mark.parametrize("url", READS)
def test_reading_prices_needs_no_token(client, offer, url):
    del client.headers["Authorization"]
    assert client.get(url).status_code == 200
