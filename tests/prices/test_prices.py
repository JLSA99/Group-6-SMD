NEW_OFFER = {"product_id": 1, "store_id": 2, "price": "1.99", "currency": "eur"}


def create_offer(client, **changes):
    response = client.post("/api/prices/offers", json={**NEW_OFFER, **changes})
    assert response.status_code == 201
    return response.json()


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
