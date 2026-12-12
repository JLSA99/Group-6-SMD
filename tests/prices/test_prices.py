from datetime import datetime, timedelta, timezone

NEW_OFFER = {"product_id": 1, "store_id": 2, "price": "1.99", "currency": "eur"}


def create_offer(client, **changes):
    response = client.post("/api/prices/offers", json={**NEW_OFFER, **changes})
    assert response.status_code == 201
    return response.json()


def days_ago(days):
    """A timestamp `days` days before now, as the API expects it."""
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


# ---------- Creating a price ----------


def test_create_offer_saves_it_and_fills_id_and_date(client):
    offer = create_offer(client)
    assert offer["id"] == 1
    assert offer["price"] == "1.99"
    assert offer["currency"] == "EUR"
    assert offer["observed_at"].endswith("Z")


def test_price_must_be_above_zero(client):
    response = client.post("/api/prices/offers", json={**NEW_OFFER, "price": "0"})
    assert response.status_code == 422


def test_price_has_at_most_two_decimals(client):
    response = client.post("/api/prices/offers", json={**NEW_OFFER, "price": "1.999"})
    assert response.status_code == 422


def test_currency_must_have_three_letters(client):
    response = client.post("/api/prices/offers", json={**NEW_OFFER, "currency": "EU"})
    assert response.status_code == 422


# ---------- Listing prices ----------


def test_list_offers_shows_every_price(client):
    create_offer(client)
    create_offer(client, price="2.49")
    response = client.get("/api/prices/offers")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_list_offers_can_filter_by_product(client):
    create_offer(client, product_id=1)
    create_offer(client, product_id=5)
    response = client.get("/api/prices/offers", params={"product_id": 5})
    offers = response.json()
    assert len(offers) == 1
    assert offers[0]["product_id"] == 5


def test_list_offers_can_filter_by_store(client):
    create_offer(client, store_id=2)
    create_offer(client, store_id=3)
    offers = client.get("/api/prices/offers", params={"store_id": 3}).json()
    assert [offer["store_id"] for offer in offers] == [3]


def test_list_offers_is_sorted_oldest_first(client):
    create_offer(client, price="3.00", observed_at=days_ago(1))
    create_offer(client, price="1.00", observed_at=days_ago(10))
    create_offer(client, price="2.00", observed_at=days_ago(5))
    offers = client.get("/api/prices/offers").json()
    assert [offer["price"] for offer in offers] == ["1.00", "2.00", "3.00"]


# ---------- Observed at ----------


def test_observed_at_can_be_sent_for_older_readings(client):
    offer = create_offer(client, observed_at="2026-11-01T10:00:00Z")
    assert offer["observed_at"] == "2026-11-01T10:00:00Z"


def test_observed_at_cannot_be_in_the_future(client):
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    response = client.post("/api/prices/offers", json={**NEW_OFFER, "observed_at": future})
    assert response.status_code == 422


# ---------- Lowest price ----------


def test_lowest_offer_is_the_cheapest_store(client):
    create_offer(client, store_id=1, price="5.00")
    create_offer(client, store_id=2, price="4.50")
    create_offer(client, store_id=3, price="6.00")
    lowest = client.get("/api/prices/offers/lowest", params={"product_id": 1}).json()
    assert lowest["store_id"] == 2
    assert lowest["price"] == "4.50"


def test_lowest_offer_uses_only_the_latest_price_of_each_store(client):
    # Store 1 was cheaper before, but its price went up.
    create_offer(client, store_id=1, price="3.00", observed_at=days_ago(5))
    create_offer(client, store_id=1, price="7.00", observed_at=days_ago(1))
    create_offer(client, store_id=2, price="5.00", observed_at=days_ago(2))
    lowest = client.get("/api/prices/offers/lowest", params={"product_id": 1}).json()
    assert lowest["store_id"] == 2
    assert lowest["price"] == "5.00"


def test_lowest_offer_of_a_product_without_prices_is_404(client):
    response = client.get("/api/prices/offers/lowest", params={"product_id": 99})
    assert response.status_code == 404
    assert response.json() == {"detail": "This product has no prices yet"}


# ---------- Price history (stats) ----------


def test_stats_over_the_last_30_days(client):
    create_offer(client, store_id=1, price="10.00", observed_at=days_ago(40))  # too old
    create_offer(client, store_id=1, price="8.00", observed_at=days_ago(20))
    create_offer(client, store_id=2, price="9.00", observed_at=days_ago(10))
    create_offer(client, store_id=1, price="6.00", observed_at=days_ago(1))
    stats = client.get("/api/prices/offers/stats", params={"product_id": 1}).json()
    assert stats["days"] == 30
    assert stats["offers_count"] == 3
    assert stats["current_lowest"] == "6.00"
    assert stats["min"] == "6.00"
    assert stats["max"] == "9.00"
    assert stats["average"] == "7.67"  # (8 + 9 + 6) / 3
    # 30 days ago the lowest price was 10.00 (store 1), now it is 6.00: -40 %.
    assert stats["change_percent"] == "-40.00"


def test_stats_follow_the_best_price_over_time(client):
    # Same readings as above. The best price (cheapest store at each moment) was
    # 10.00 for 10 days, 8.00 for 19 days (store 2's 9.00 never beat it), then 6.00 for 1 day.
    create_offer(client, store_id=1, price="10.00", observed_at=days_ago(40))
    create_offer(client, store_id=1, price="8.00", observed_at=days_ago(20))
    create_offer(client, store_id=2, price="9.00", observed_at=days_ago(10))
    create_offer(client, store_id=1, price="6.00", observed_at=days_ago(1))
    stats = client.get("/api/prices/offers/stats", params={"product_id": 1}).json()
    assert stats["lowest_min"] == "6.00"
    assert stats["lowest_max"] == "10.00"
    assert stats["lowest_average"] == "8.60"  # (10 * 10 + 8 * 19 + 6 * 1) / 30


def test_best_price_average_with_one_store_is_its_price(client):
    create_offer(client, store_id=1, price="5.00", observed_at=days_ago(3))
    stats = client.get("/api/prices/offers/stats", params={"product_id": 1}).json()
    assert stats["lowest_min"] == stats["lowest_max"] == stats["lowest_average"] == "5.00"


def test_stats_change_starts_from_the_first_price_when_the_product_is_new(client):
    create_offer(client, store_id=1, price="20.00", observed_at=days_ago(5))
    create_offer(client, store_id=1, price="25.00", observed_at=days_ago(1))
    stats = client.get("/api/prices/offers/stats", params={"product_id": 1}).json()
    assert stats["change_percent"] == "25.00"


def test_stats_can_use_another_number_of_days(client):
    create_offer(client, price="4.00", observed_at=days_ago(20))
    create_offer(client, price="2.00", observed_at=days_ago(3))
    stats = client.get("/api/prices/offers/stats", params={"product_id": 1, "days": 7}).json()
    assert stats["days"] == 7
    assert stats["offers_count"] == 1
    assert stats["average"] == "2.00"


def test_stats_days_must_be_between_1_and_365(client):
    response = client.get("/api/prices/offers/stats", params={"product_id": 1, "days": 0})
    assert response.status_code == 422


def test_stats_of_a_product_without_prices_is_404(client):
    response = client.get("/api/prices/offers/stats", params={"product_id": 99})
    assert response.status_code == 404


# ---------- One offer: read, correct, delete ----------


def test_read_one_offer(client):
    offer = create_offer(client)
    response = client.get(f"/api/prices/offers/{offer['id']}")
    assert response.status_code == 200
    assert response.json() == offer


def test_read_missing_offer_is_404(client):
    response = client.get("/api/prices/offers/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Price offer not found"}


def test_update_changes_only_the_fields_sent(client):
    offer = create_offer(client, url="https://shop.example/a")
    response = client.patch(f"/api/prices/offers/{offer['id']}", json={"price": "1.79"})
    assert response.status_code == 200
    updated = response.json()
    assert updated["price"] == "1.79"
    assert updated["url"] == "https://shop.example/a"
    assert updated["product_id"] == offer["product_id"]
    assert updated["observed_at"] == offer["observed_at"]


def test_update_uppercases_currency_and_can_remove_the_link(client):
    offer = create_offer(client, url="https://shop.example/a")
    response = client.patch(
        f"/api/prices/offers/{offer['id']}", json={"currency": "usd", "url": None}
    )
    assert response.status_code == 200
    assert response.json()["currency"] == "USD"
    assert response.json()["url"] is None


def test_update_refuses_bad_values(client):
    offer = create_offer(client)
    path = f"/api/prices/offers/{offer['id']}"
    assert client.patch(path, json={"price": "0"}).status_code == 422
    assert client.patch(path, json={"price": None}).status_code == 422
    assert client.patch(path, json={"observed_at": days_ago(-1)}).status_code == 422
    # The reading was not changed.
    assert client.get(path).json()["price"] == "1.99"


def test_update_missing_offer_is_404(client):
    response = client.patch("/api/prices/offers/999", json={"price": "1.00"})
    assert response.status_code == 404


def test_delete_removes_the_offer(client):
    offer = create_offer(client)
    response = client.delete(f"/api/prices/offers/{offer['id']}")
    assert response.status_code == 204
    assert client.get(f"/api/prices/offers/{offer['id']}").status_code == 404
    assert client.delete(f"/api/prices/offers/{offer['id']}").status_code == 404


def test_lowest_price_follows_a_correction(client):
    cheap = create_offer(client, store_id=1, price="1.00")
    create_offer(client, store_id=2, price="2.00")
    client.patch(f"/api/prices/offers/{cheap['id']}", json={"price": "3.00"})
    lowest = client.get("/api/prices/offers/lowest", params={"product_id": 1}).json()
    assert lowest["price"] == "2.00"
    client.delete(f"/api/prices/offers/{cheap['id']}")
    stats = client.get("/api/prices/offers/stats", params={"product_id": 1}).json()
    assert stats["offers_count"] == 1
