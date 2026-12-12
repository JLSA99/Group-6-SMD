"""Logic of the stores module (no HTTP here; the router handles that)."""

# Step 1: Import the tools we need.
# datetime and timezone give us the current time. Decimal stores exact numbers,
# and ROUND_HALF_UP rounds the usual way (2.45 becomes 2.5).
# Session is our conversation with the database.
# prices_service gives us the prices, and models and schemas are the stores table and forms.
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.prices import service as prices_service
from app.prices.schemas import PriceOfferCreate
from app.products import service as products_service
from app.stores import connector, models, schemas


# Step 2: Get all the stores, sorted by name from A to Z.
def list_stores(db: Session):
    """All stores, sorted by name so the list is easy to read."""
    return db.query(models.Store).order_by(models.Store.name).all()


# Step 3: Find one store by its number. If it doesn't exist, we get None (nothing).
def get_store(db: Session, store_id: int):
    """One store by its id, or None if it does not exist."""
    return db.get(models.Store, store_id)


# Step 4: Find one store by its name. We use it to stop two stores having the same name.
# We compare both names in lowercase (func.lower), so "Amazon" and "amazon" count as
# the same name.
def get_store_by_name(db: Session, name: str):
    """One store by its name (capitals don't matter), or None."""
    return db.query(models.Store).filter(func.lower(models.Store.name) == name.lower()).first()


# Step 5: Add a new store.
# We take the values from the form, make a store with them, save it,
# and read it back so it has its new number and dates.
def create_store(db: Session, data: schemas.StoreCreate):
    new_store = models.Store(**data.model_dump())
    db.add(new_store)
    db.commit()
    db.refresh(new_store)
    return new_store


# Step 6: Change a store.
# We only take the values the person actually sent, put each one on the store,
# then save it and read it back.
def update_store(db: Session, store: models.Store, data: schemas.StoreUpdate):
    """Change only the fields the client sent."""
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(store, field, value)
    db.commit()
    db.refresh(store)
    return store


# Step 7: Delete a store and save the change.
# Before deleting, the router asks has_prices: if the prices module still has prices of
# this store, we don't delete it, or those prices would point to a store that is gone.
def has_prices(db: Session, store: models.Store):
    """True if the prices module has at least one price of this store."""
    return len(prices_service.list_offers(db, store_id=store.id)) > 0


def delete_store(db: Session, store: models.Store):
    db.delete(store)
    db.commit()


# Step 8: Rank the stores by how often they have the cheapest price.
# 1. We get all the prices and put them in groups, one group per product.
# 2. For each product, we keep only each store's latest price and find the lowest one.
#    We count how many products each store has a price for,
#    and how many times it has the lowest price (if two stores tie, both count).
# 3. For each store, we work out the percentage of its products where it is cheapest,
#    rounded to 1 decimal (for example 66.7).
# 4. We sort the list so the store with the highest percentage comes first.
def competitiveness(db: Session):
    """For each store: how many of its products it sells at the lowest price.

    Uses the prices module's own functions, never its table directly.
    Only the latest price of each store counts (the "current" price).
    """
    now = datetime.now(timezone.utc)
    offers = prices_service.list_offers(db)

    # Put the price readings in groups, one group per product.
    by_product = {}
    for offer in offers:
        by_product.setdefault(offer.product_id, []).append(offer)

    compared = {}  # store id -> how many products have a current price there
    best = {}  # store id -> how many of those it sells at the lowest price
    for product_offers in by_product.values():
        current = prices_service.latest_per_store(product_offers, now)
        if not current:
            continue
        lowest = min(offer.price for offer in current)
        for offer in current:
            compared[offer.store_id] = compared.get(offer.store_id, 0) + 1
            # If two stores share the lowest price, both count as best.
            if offer.price == lowest:
                best[offer.store_id] = best.get(offer.store_id, 0) + 1

    results = []
    for store in list_stores(db):
        products = compared.get(store.id, 0)
        wins = best.get(store.id, 0)
        share = Decimal("0") if products == 0 else Decimal(wins * 100) / products
        results.append(
            {
                "store_id": store.id,
                "name": store.name,
                "products_compared": products,
                "best_price_count": wins,
                "share_percent": share.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP),
            }
        )
    # Most competitive store first.
    results.sort(key=lambda row: row["share_percent"], reverse=True)
    return results


# Step 9: Bring in the latest prices of one store with the connector.
# 1. We ask the products module for all products, and make a dictionary
#    barcode -> product id, so we know which product each price belongs to.
# 2. We ask the connector for the store's prices: from the sample file,
#    or live from eBay if source is "ebay".
# 3. For each price, if we know the product, we save it through the prices module
#    (as a new reading, so the price history grows). If we don't know the product,
#    we skip it and write down its barcode.
# 4. If the price is the same as the store's last saved price for that product,
#    we don't save it again, so clicking twice does not repeat points in the history.
def fetch_prices(db: Session, store: models.Store, source: str = "sample"):
    """Read the store's prices with the connector and save them as new price readings."""
    product_ids = {
        product.ean: product.id
        for product in products_service.list_products(db)
        if product.ean is not None
    }
    if source == "ebay":
        rows = connector.read_ebay_prices(list(product_ids))
    else:
        rows = connector.read_sample_prices(store.name)

    # The last saved price of each product in this store (oldest first, so the newest wins).
    last_price = {}
    for old in prices_service.list_offers(db, store_id=store.id):
        last_price[old.product_id] = old.price

    saved = 0
    skipped = []
    for row in rows:
        product_id = product_ids.get(row["ean"])
        if product_id is None:
            skipped.append(row["ean"])
            continue
        if last_price.get(product_id) == Decimal(row["price"]):
            continue
        offer = PriceOfferCreate(
            product_id=product_id, store_id=store.id, price=row["price"], url=row.get("url")
        )
        prices_service.create_offer(db, offer)
        saved += 1
    return {"store_id": store.id, "prices_saved": saved, "skipped_eans": skipped}


# Step 10: Work out the delivery price of a basket in one store.
# If the store has a free shipping amount and the basket reaches it, delivery is free.
# Otherwise the store charges its normal shipping cost.
def shipping_for(store: models.Store, subtotal: Decimal):
    """The shipping cost of an order of `subtotal` euros in this store."""
    threshold = store.free_shipping_threshold
    if threshold is not None and subtotal >= threshold:
        return Decimal("0.00")
    return store.shipping_cost


# Step 11a: Join the lines of the same product, so a product sent twice
# (1 + 2 iPhones) counts once with quantity 3. The dictionary keeps the basket's order.
def join_lines(items: list[schemas.BasketItem]):
    """product id -> total quantity."""
    quantities = {}
    for item in items:
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity
    return quantities


# Step 11b: The products of the basket that the products module does not know.
# The router answers 404 if this list is not empty.
def unknown_products(db: Session, items: list[schemas.BasketItem]):
    """The product ids of the basket that don't exist, sorted."""
    known = {product.id for product in products_service.list_products(db)}
    return sorted({item.product_id for item in items} - known)


# Step 11: Work out how much a whole basket costs in each store, with delivery.
# 0. We join repeated lines with Step 11a.
# 1. For each product of the basket, we ask the prices module for its prices
#    and keep only each store's latest price, like in Step 8.
#    We keep them in a dictionary: store id -> {product id -> price}.
# 2. For each store, we add up price x quantity of every product it sells,
#    and we write down the products it does not sell.
# 3. We add the delivery price with Step 10. A store that sells nothing of the basket
#    gets no delivery price, because nobody would order there.
# 4. Only a store that sells EVERY product gets a total. A store with missing products
#    gets total None (null in the JSON), because its price is for fewer products and
#    would look cheaper than it really is. Its subtotal still shows what it does have.
# 5. We sort the list by how many products are missing (0 first), and then by the
#    cheapest price. So stores that sell everything come first, and a store that sells
#    nothing of the basket goes last, not above a store that has part of it.
def basket_cost(db: Session, items: list[schemas.BasketItem]):
    """For each store: the cost of the whole basket, shipping included."""
    now = datetime.now(timezone.utc)
    quantities = join_lines(items)

    prices = {}  # store id -> {product id -> latest price there}
    for product_id in quantities:
        offers = prices_service.list_offers(db, product_id=product_id)
        for offer in prices_service.latest_per_store(offers, now):
            prices.setdefault(offer.store_id, {})[product_id] = offer.price

    results = []
    for store in list_stores(db):
        store_prices = prices.get(store.id, {})
        subtotal = Decimal("0.00")
        missing = []
        for product_id, quantity in quantities.items():
            price = store_prices.get(product_id)
            if price is None:
                missing.append(product_id)
            else:
                subtotal += price * quantity
        sells_something = len(missing) < len(quantities)
        shipping = shipping_for(store, subtotal) if sells_something else Decimal("0.00")
        results.append(
            {
                "store_id": store.id,
                "name": store.name,
                "has_all_products": not missing,
                "missing_product_ids": missing,
                "subtotal": subtotal,
                "shipping": shipping,
                "total": None if missing else subtotal + shipping,
            }
        )
    # Fewest missing products first, then the cheapest price first.
    results.sort(
        key=lambda row: (len(row["missing_product_ids"]), row["subtotal"] + row["shipping"])
    )
    return results
