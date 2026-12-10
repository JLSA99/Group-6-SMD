"""A price is only saved for a product and a store that exist (asked through their API)."""

import io
import json
from urllib.error import HTTPError, URLError

import pytest

from app.main import app
from app.prices import clients
from app.prices.router import exists_lookups

OFFER = {"product_id": 1, "store_id": 2, "price": "1.99"}


def use_lookups(product, store):
    """Replace the calls to products and stores with fakes for one test."""
    app.dependency_overrides[exists_lookups] = lambda: {"product": product, "store": store}


def test_offer_for_existing_product_and_store_is_saved(client):
    use_lookups(lambda product_id: product_id == 1, lambda store_id: store_id == 2)
    assert client.post("/api/prices/offers", json=OFFER).status_code == 201


def test_offer_for_missing_product_is_404_and_not_saved(client):
    use_lookups(lambda product_id: False, lambda store_id: True)
    response = client.post("/api/prices/offers", json=OFFER)
    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"
    assert client.get("/api/prices/offers").json() == []


def test_offer_for_missing_store_is_404_and_not_saved(client):
    use_lookups(lambda product_id: True, lambda store_id: False)
    response = client.post("/api/prices/offers", json=OFFER)
    assert response.status_code == 404
    assert response.json()["detail"] == "Store not found"
    assert client.get("/api/prices/offers").json() == []


def test_offer_is_503_when_products_or_stores_do_not_answer(client):
    def no_answer(item_id):
        raise clients.LookupUnavailable("connection refused")

    use_lookups(no_answer, lambda store_id: True)
    assert client.post("/api/prices/offers", json=OFFER).status_code == 503
    assert client.get("/api/prices/offers").json() == []


# ---------- the HTTP client itself, without a server ----------


@pytest.mark.parametrize(
    ("check", "path"),
    [(clients.product_exists, "/api/products/7"), (clients.store_exists, "/api/stores/7")],
)
def test_client_asks_the_right_route(monkeypatch, check, path):
    asked = []

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(url, timeout):
        asked.append(url)
        return Answer()

    monkeypatch.setattr(clients, "urlopen", fake_urlopen)
    assert check(7) is True
    assert asked[0].endswith(path)


def test_client_without_a_server_raises_lookup_unavailable(monkeypatch):
    def refuse(url, timeout):
        raise URLError("connection refused")

    monkeypatch.setattr(clients, "urlopen", refuse)
    with pytest.raises(clients.LookupUnavailable):
        clients.store_exists(1)


@pytest.mark.parametrize(("detail", "expected"), [("Store not found", False), ("Not Found", None)])
def test_client_reads_the_404_message(monkeypatch, detail, expected):
    """Stores' own "Store not found" means no such store; a plain 404 means the route is missing."""

    def answer_404(url, timeout):
        body = io.BytesIO(json.dumps({"detail": detail}).encode())
        raise HTTPError(url, 404, "Not Found", {}, body)

    monkeypatch.setattr(clients, "urlopen", answer_404)
    if expected is None:
        with pytest.raises(clients.LookupUnavailable):
            clients.store_exists(1)
    else:
        assert clients.store_exists(1) is expected
