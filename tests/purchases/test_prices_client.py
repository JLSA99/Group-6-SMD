"""The HTTP client to prices. No network: urlopen is replaced in each test."""

import io
import json
from decimal import Decimal
from urllib.error import HTTPError, URLError

import pytest

from app.purchases import prices_client


def http_error(code, body):
    return HTTPError("url", code, "error", {}, io.BytesIO(json.dumps(body).encode()))


def test_client_reads_the_average_of_30_days(monkeypatch):
    def fake_urlopen(url, timeout):
        assert url.endswith("/api/prices/offers/stats?product_id=7&days=30")
        body = {"product_id": 7, "days": 30, "average": "949.50", "min": "900.00"}
        return io.BytesIO(json.dumps(body).encode())

    monkeypatch.setattr(prices_client, "urlopen", fake_urlopen)
    assert prices_client.get_average_price(7) == Decimal("949.50")


def test_client_product_without_prices_is_none(monkeypatch):
    def fake_urlopen(url, timeout):
        raise http_error(404, {"detail": "This product has no prices yet"})

    monkeypatch.setattr(prices_client, "urlopen", fake_urlopen)
    assert prices_client.get_average_price(7) is None


@pytest.mark.parametrize(
    "error",
    [
        http_error(404, {"detail": "Not Found"}),  # prices route missing
        http_error(500, {"detail": "boom"}),
        URLError("connection refused"),
        TimeoutError(),
    ],
)
def test_client_problems_raise_prices_unavailable(monkeypatch, error):
    def fake_urlopen(url, timeout):
        raise error

    monkeypatch.setattr(prices_client, "urlopen", fake_urlopen)
    with pytest.raises(prices_client.PricesUnavailable):
        prices_client.get_average_price(7)


@pytest.mark.parametrize("body", ["not json", "{}", '{"average": "abc"}'])
def test_client_unreadable_answer_raises_prices_unavailable(monkeypatch, body):
    monkeypatch.setattr(prices_client, "urlopen", lambda url, timeout: io.BytesIO(body.encode()))
    with pytest.raises(prices_client.PricesUnavailable):
        prices_client.get_average_price(7)
