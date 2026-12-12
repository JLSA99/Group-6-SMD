"""Ids in addresses must fit the database: a number that is too large is a 422, not a 500."""

import pytest


@pytest.mark.parametrize(
    "url",
    [
        "/api/prices/offers?product_id=100000000000000000000",
        "/api/prices/offers/lowest?product_id=100000000000000000000",
        "/api/prices/offers/stats?product_id=100000000000000000000",
        "/api/prices/offers/100000000000000000000",
        "/api/prices/offers?product_id=0",
    ],
)
def test_ids_too_large_for_the_database_are_422_not_500(client, url):
    assert client.get(url).status_code == 422


@pytest.mark.parametrize("currency", ["!!!", "E1R", "€€€"])
def test_currency_must_be_three_letters(client, currency):
    offer = {"product_id": 1, "store_id": 2, "price": "1.99", "currency": currency}
    assert client.post("/api/prices/offers", json=offer).status_code == 422
