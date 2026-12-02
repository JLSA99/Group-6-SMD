"""Sample data for the demo (Database shared job, issue #9, Sara F.).

Fills an empty database with stores, products, prices, a demo user and a shopping list,
so everyone can open the app and see something. Run it with:
    uv run python -m app.seed
It does nothing if there are stores already, so running it twice is safe.
"""

# Step 1: Import the tools we need.
# json reads the products file. Path finds it next to this file.
# timedelta lets us go back in time ("60 days ago"). Decimal keeps prices exact.
# We import app.main so every module's tables are known before we create them.
# Then we import the service and schemas of each module, because we add the data
# with each module's own functions, never by writing in its tables ourselves.
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import app.main  # noqa: F401
from app.baskets import service as baskets_service
from app.baskets.schemas import ShoppingListCreate
from app.database import Base, SessionLocal, engine
from app.prices import service as prices_service
from app.prices.schemas import PriceOfferCreate
from app.products import service as products_service
from app.products.schemas import ProductCreate
from app.purchases import service as purchases_service
from app.purchases.schemas import BudgetCreate, PurchaseCreate
from app.stores import connector
from app.stores import service as stores_service
from app.stores.schemas import StoreCreate
from app.users import service as users_service
from app.users.schemas import PriceAlertCreate, UserCreate

# Step 2: The stores. Their names match the connector's sample price file.
# The shipping costs are examples for the demo, not the stores' real conditions.
STORES = [
    {
        "name": "Amazon",
        "website": "https://www.amazon.es",
        "shipping_cost": "3.99",
        "free_shipping_threshold": "35.00",
    },
    {
        "name": "MediaMarkt",
        "website": "https://www.mediamarkt.es",
        "shipping_cost": "4.99",
        "free_shipping_threshold": "50.00",
    },
    {
        "name": "PcComponentes",
        "website": "https://www.pccomponentes.com",
        "shipping_cost": "5.99",
        "free_shipping_threshold": "50.00",
    },
    {
        "name": "El Corte Inglés",
        "website": "https://www.elcorteingles.es",
        "shipping_cost": "4.95",
        "free_shipping_threshold": "60.00",
    },
    {"name": "Fnac", "website": "https://www.fnac.es", "shipping_cost": "3.95"},
]

# Step 3: The products: 16 real electronics with their real barcodes (ean),
# saved in sample_products.json next to this file.
PRODUCTS_FILE = Path(__file__).parent / "sample_products.json"

# Step 4: An example price history, so prices go up and down over time.
# Each pair is (how many days ago, how much the price was compared with today).
# There is one price every week for about 3 months, so the price chart looks real.
# For example (5, "0.90") means: 5 days ago (Black Friday) it was 10% cheaper.
HISTORY = [
    (84, "1.08"), (77, "1.07"), (70, "1.09"), (63, "1.06"),
    (56, "1.05"), (49, "1.07"), (42, "1.04"), (35, "1.03"),
    (28, "1.05"), (21, "1.02"), (14, "1.01"), (5, "0.90"),
]  # fmt: skip

# Step 5: A demo user everyone can log in with.
DEMO_USER = {"email": "demo@shoppingdetective.es", "name": "Demo", "password": "demo12345"}

# Step 5b: What the demo user bought, so the purchases page and "Saved this month" have data.
# Each pair is (product barcode, how many days ago). The user bought each one in the store
# with the cheapest price, at that price. Days are counted back from today but never before
# the 1st of the month, so these purchases always fall in the current month.
DEMO_PURCHASES = [("0195950543742", 6), ("0840080503097", 3), ("1200130019302", 1)]
# One purchase from last month, so the page shows more than one month.
LAST_MONTH_PURCHASE = "5099206129382"  # Logitech MX Master 3S
# The budget of the current month.
DEMO_BUDGET = "1000.00"


# Step 6: Fill the database, but only if it has no stores yet.
# 1. Add the stores and the products.
# 2. For each store, read today's prices with the connector and save the older prices
#    of Step 4 first, rounded to 2 decimals.
# 3. Save today's prices with fetch_prices, the same function the API uses.
# 4. Add the demo user, a shopping list with three products, and two price alerts:
#    one already reached (the price is below the target) and one still waiting.
# It gives back True if it added the data, and False if the database already had stores.
def seed(db):
    """Add the sample data. Returns False (and does nothing) if there are stores already."""
    if stores_service.list_stores(db):
        return False

    stores = [stores_service.create_store(db, StoreCreate(**data)) for data in STORES]
    with open(PRODUCTS_FILE, encoding="utf-8") as file:
        products_data = json.load(file)
    products = [products_service.create_product(db, ProductCreate(**p)) for p in products_data]
    product_ids = {product.ean: product.id for product in products}

    now = datetime.now(timezone.utc)
    for store in stores:
        for row in connector.read_sample_prices(store.name):
            for days_ago, factor in HISTORY:
                old_price = Decimal(row["price"]) * Decimal(factor)
                offer = PriceOfferCreate(
                    product_id=product_ids[row["ean"]],
                    store_id=store.id,
                    price=old_price.quantize(Decimal("0.01")),
                    url=row["url"],
                    observed_at=now - timedelta(days=days_ago),
                )
                prices_service.create_offer(db, offer)
        stores_service.fetch_prices(db, store)

    user = users_service.create_user(db, UserCreate(**DEMO_USER))
    # AirPods Pro 3, Kindle Paperwhite and Echo Dot: three gifts sold in several stores.
    gift_eans = ["0195950543742", "0840268998295", "0840080503097"]
    items = [{"product_id": product_ids[ean], "quantity": 1} for ean in gift_eans]
    baskets_service.create_list(
        db, ShoppingListCreate(user_id=user.id, name="Christmas gifts", items=items)
    )
    # AirPods Pro 3: cheapest now 215.00, target 220.00, so the alert is reached.
    # Kindle Paperwhite: cheapest now 208.99, target 180.00, so it is still waiting.
    for ean, target in [("0195950543742", "220.00"), ("0840268998295", "180.00")]:
        alert = PriceAlertCreate(user_id=user.id, product_id=product_ids[ean], target_price=target)
        users_service.create_alert(db, alert)

    add_demo_purchases(db, user.id, stores, product_ids, now)
    return True


# Step 6b: Add the demo user's purchases and the budget of this month.
# 1. Find the cheapest store and price of each product in the connector's sample prices.
# 2. Add the purchases of this month and one of last month, at those prices.
# 3. Add the budget of this month.
def add_demo_purchases(db, user_id, stores, product_ids, now):
    cheapest = {}  # barcode -> (store id, price)
    for store in stores:
        for row in connector.read_sample_prices(store.name):
            price = Decimal(row["price"])
            if row["ean"] not in cheapest or price < cheapest[row["ean"]][1]:
                cheapest[row["ean"]] = (store.id, price)

    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    bought = [(ean, max(now - timedelta(days=days), month_start)) for ean, days in DEMO_PURCHASES]
    bought.append((LAST_MONTH_PURCHASE, month_start - timedelta(days=10)))
    for ean, when in bought:
        store_id, price = cheapest[ean]
        purchase = PurchaseCreate(
            user_id=user_id,
            product_id=product_ids[ean],
            store_id=store_id,
            price_paid=price,
            purchased_at=when,
        )
        purchases_service.create_purchase(db, purchase)

    budget = BudgetCreate(user_id=user_id, month=now.strftime("%Y-%m"), amount=DEMO_BUDGET)
    purchases_service.create_budget(db, budget)


# Step 7: What happens when we run "uv run python -m app.seed".
# We create the tables if they don't exist yet, open a conversation with the database,
# fill it, and print what happened.
def main():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if seed(db):
            print("Sample data added: 5 stores, 16 products, prices, alerts, a list and purchases.")
        else:
            print("The database already has stores, so nothing was added.")


if __name__ == "__main__":
    main()
