# Step 1: Import what we need. SessionLocal opens a conversation with the database,
# and seed is the function that adds the sample data.
from datetime import datetime, timezone

from app.database import SessionLocal
from app.seed import seed


# Step 2: Check that the sample data is added, and that the app can use it.
# "client" makes sure the test starts with empty tables.
def test_seed_fills_an_empty_database(client):
    with SessionLocal() as db:
        assert seed(db) is True

    assert len(client.get("/api/stores").json()) == 5
    assert len(client.get("/api/products").json()) == 16
    # The demo user has 2 price alerts.
    login = client.post(
        "/api/users/login", json={"email": "demo@shoppingdetective.es", "password": "demo12345"}
    )
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert len(client.get("/api/users/alerts", headers=headers).json()) == 2
    # Every store has prices, so each one is compared on some products.
    for row in client.get("/api/stores/competitiveness").json():
        assert row["products_compared"] > 0
    # The iPhone 17 (product 1) is sold in 4 stores, with 13 prices each (12 old and today).
    assert len(client.get("/api/prices/offers", params={"product_id": 1}).json()) == 52
    # The demo user has 4 purchases (3 this month, 1 last month) and this month's budget.
    assert len(client.get("/api/purchases", params={"user_id": 1}, headers=headers).json()) == 4
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    this_month = client.get(
        "/api/purchases", params={"user_id": 1, "month": month}, headers=headers
    ).json()
    assert len(this_month) == 3
    budgets = client.get(
        "/api/purchases/budgets", params={"user_id": 1, "month": month}, headers=headers
    ).json()
    assert budgets[0]["amount"] == "1000.00"


# Step 3: Check that running the seed a second time adds nothing.
def test_seed_twice_adds_nothing(client):
    with SessionLocal() as db:
        assert seed(db) is True
        assert seed(db) is False

    assert len(client.get("/api/stores").json()) == 5
