"""The logic of purchases without HTTP: month ranges and the savings calculation."""

from datetime import date, datetime, timezone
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


# ---------- Forecast of the month (no database needed) ----------


def test_forecast_on_the_first_day_projects_the_whole_month():
    result = service.forecast_of_month(
        Decimal("10.00"), Decimal("0.00"), "2027-02", today=date(2027, 2, 1)
    )
    assert result == {"forecast": Decimal("280.00"), "over_budget_forecast": False}


def test_forecast_on_the_last_day_is_what_was_spent():
    result = service.forecast_of_month(
        Decimal("310.00"), Decimal("300.00"), "2026-12", today=date(2026, 12, 31)
    )
    assert result == {"forecast": Decimal("310.00"), "over_budget_forecast": True}


def test_forecast_of_a_future_month_is_what_is_recorded():
    result = service.forecast_of_month(
        Decimal("20.00"), Decimal("100.00"), "2027-03", today=date(2026, 12, 10)
    )
    assert result == {"forecast": Decimal("20.00"), "over_budget_forecast": False}


def test_forecast_rounds_to_the_cent():
    # 10.00 in 3 days -> 10 * 31 / 3 = 103.333... -> 103.33
    result = service.forecast_of_month(
        Decimal("10.00"), Decimal("0.00"), "2026-12", today=date(2026, 12, 3)
    )
    assert result["forecast"] == Decimal("103.33")
