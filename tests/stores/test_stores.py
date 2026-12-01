# Step 1: Import the tools we need for the test.
# Decimal stores exact numbers like 7.20.
# SessionLocal opens a conversation with the database, and Store is the table we test.
from decimal import Decimal

from app.database import SessionLocal
from app.stores.models import Store


# Step 2: Check that a store is saved with the right prices.
# "client" makes sure the test starts with empty tables.
def test_store_is_saved_with_exact_money(client):
    # Step 3: Open a conversation with the database and make a new store.
    # We give it a name, a website and its delivery prices, but no country.
    db = SessionLocal()
    store = Store(
        name="Mercadona",
        website="https://www.mercadona.es",
        shipping_cost=Decimal("7.20"),
        free_shipping_threshold=Decimal("60.00"),
    )

    # Step 4: Save the store and read it back from the database.
    db.add(store)
    db.commit()
    db.refresh(store)

    # Step 5: Check what the database gave back.
    # It is the first store, so its number is 1. The country was filled in as "ES" by itself.
    # The price is exactly 7.20, and the created date was filled in by itself.
    assert store.id == 1
    assert store.country == "ES"
    assert store.shipping_cost == Decimal("7.20")
    assert store.created_at is not None

    # Step 6: Close the conversation with the database.
    db.close()
