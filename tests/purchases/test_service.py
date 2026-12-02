"""The logic of purchases without HTTP: month ranges and the savings calculation."""

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.purchases import prices_client, service


def purchase(product_id, price_paid):
    return SimpleNamespace(product_id=product_id, price_paid=Decimal(price_paid))


def test_month_range_is_the_whole_month_in_utc():
    start, end = service.month_range("2026-02")
    assert start == datetime(2026, 2, 1, tzinfo=timezone.utc)
    assert end == datetime(2026, 3, 1, tzinfo=timezone.utc)


def test_month_range_of_december_ends_in_january_of_the_next_year():
    start, end = service.month_range("2026-12")
    assert start == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert end == datetime(2027, 1, 1, tzinfo=timezone.utc)


def test_saved_is_average_price_minus_price_paid():
    averages = {1: Decimal("100.00"), 2: Decimal("20.00")}
    purchases = [purchase(1, "90.00"), purchase(2, "15.50")]
    assert service.total_saved(purchases, averages.get) == Decimal("14.50")


def test_paying_more_than_the_average_lowers_the_saving():
    purchases = [purchase(1, "90.00"), purchase(1, "120.00")]
    assert service.total_saved(purchases, lambda product_id: Decimal("100.00")) == Decimal("-10.00")


def test_product_without_prices_adds_nothing():
    purchases = [purchase(1, "90.00"), purchase(2, "15.00")]
    averages = {1: Decimal("100.00")}  # product 2 has no prices
    assert service.total_saved(purchases, averages.get) == Decimal("10.00")


def test_no_purchases_saved_nothing():
    assert service.total_saved([], lambda product_id: Decimal("1.00")) == Decimal("0.00")


def test_prices_is_asked_once_per_product():
    asked = []

    def average(product_id):
        asked.append(product_id)
        return Decimal("10.00")

    service.total_saved([purchase(1, "5.00"), purchase(1, "6.00"), purchase(2, "7.00")], average)
    assert asked == [1, 2]


def test_prices_down_stops_the_calculation():
    def prices_down(product_id):
        raise prices_client.PricesUnavailable("connection refused")

    with pytest.raises(prices_client.PricesUnavailable):
        service.total_saved([purchase(1, "5.00")], prices_down)
