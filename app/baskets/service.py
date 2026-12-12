"""Logic of the baskets module (no HTTP here; the router handles that)."""

import itertools
from decimal import Decimal

from sqlalchemy.orm import Session

from app.baskets import models, schemas

ZERO = Decimal("0.00")
MAX_QUANTITY = 1000  # the most of one product in a list, as in schemas.py

# ---------- Shopping lists (CRUD) ----------


def create_list(db: Session, data: schemas.ShoppingListCreate):
    new_list = models.ShoppingList(
        user_id=data.user_id,
        name=data.name,
        items=[
            models.ShoppingListItem(product_id=item.product_id, quantity=item.quantity)
            for item in data.items
        ],
    )
    db.add(new_list)
    db.commit()
    db.refresh(new_list)
    return new_list


def list_lists(db: Session, user_id=None):
    query = db.query(models.ShoppingList)
    if user_id is not None:
        query = query.filter(models.ShoppingList.user_id == user_id)
    return query.order_by(models.ShoppingList.id).all()


def get_list(db: Session, user_id, list_id):
    """One list of this user, or None (a list of another user is treated as unknown)."""
    return (
        db.query(models.ShoppingList)
        .filter(models.ShoppingList.id == list_id, models.ShoppingList.user_id == user_id)
        .first()
    )


def update_list(db: Session, shopping_list, data: schemas.ShoppingListUpdate):
    """Change only the fields that were sent. New items replace all the old ones."""
    if data.name is not None:
        shopping_list.name = data.name
    if data.items is not None:
        # The relationship has cascade="all, delete-orphan", so the old items are deleted.
        shopping_list.items = [
            models.ShoppingListItem(product_id=item.product_id, quantity=item.quantity)
            for item in data.items
        ]
    db.commit()
    db.refresh(shopping_list)
    return shopping_list


def add_item(db: Session, shopping_list, product_id, quantity):
    """Add one product to the list, in one step on the server.

    If the product is already in the list, the quantities add up (at most 1000). Done here,
    not by sending the whole list again, so two quick adds can't overwrite each other.
    """
    for item in shopping_list.items:
        if item.product_id == product_id:
            item.quantity = min(item.quantity + quantity, MAX_QUANTITY)
            break
    else:
        shopping_list.items.append(
            models.ShoppingListItem(product_id=product_id, quantity=quantity)
        )
    db.commit()
    db.refresh(shopping_list)
    return shopping_list


def delete_list(db: Session, shopping_list):
    """Delete the list and, through the cascade, its items."""
    db.delete(shopping_list)
    db.commit()


def delete_all_lists(db: Session, user_id):
    """Delete every list of this user and their items, for account deletion.

    Each list is deleted through the session (not with a bulk delete), so the cascade
    also removes its items. Returns how many lists were deleted.
    """
    lists = list_lists(db, user_id)
    for shopping_list in lists:
        db.delete(shopping_list)
    db.commit()
    return len(lists)


# ---------- Cheapest basket (calculated result) ----------


def shipping_for(store, subtotal):
    """Shipping of an order of `subtotal` in this store: free from its threshold on."""
    threshold = store["free_shipping_threshold"]
    if threshold is not None and subtotal >= threshold:
        return ZERO
    return store["shipping_cost"]


def cheapest_basket(items, prices, stores):
    """Compare buying the whole list in one store with splitting it across stores.

    items:  list of (product_id, quantity)
    prices: {product_id: {store_id: latest price}}         (from the prices module)
    stores: {store_id: {name, shipping_cost, free_shipping_threshold}} (from stores)

    Returns a dict with the shape of schemas.CheapestBasketOut (without list_id and name).
    """
    # Step 1: products that no known store sells are left out of both options.
    unavailable = []
    available = []
    for product_id, quantity in items:
        store_prices = {
            store_id: price
            for store_id, price in prices.get(product_id, {}).items()
            if store_id in stores
        }
        if store_prices:
            available.append((product_id, quantity, store_prices))
        else:
            unavailable.append(product_id)

    if not available:
        return {
            "unavailable_product_ids": unavailable,
            "one_store": None,
            "split": None,
            "best": None,
            "savings": ZERO,
        }

    # Step 2: one store. Only stores that sell every available product count.
    # Then the cheapest total wins (the lower store id wins a tie, so the result is stable).
    one_store = None
    for store_id in sorted(stores):
        if not all(store_id in store_prices for _, _, store_prices in available):
            continue
        subtotal = sum(
            (store_prices[store_id] * quantity for _, quantity, store_prices in available), ZERO
        )
        shipping = shipping_for(stores[store_id], subtotal)
        option = {
            "store_id": store_id,
            "store_name": stores[store_id]["name"],
            "subtotal": subtotal,
            "shipping": shipping,
            "total": subtotal + shipping,
        }
        if one_store is None or option["total"] < one_store["total"]:
            one_store = option

    # Step 3: split. The cheapest way to buy the list across 2 or more stores, shipping
    # included: every store used charges its own shipping, so adding a store only pays off
    # when its lower prices save more than its shipping costs (see best_split).
    split = best_split(available, stores)

    # Step 4: which option is cheaper, and by how much. One store wins a tie.
    if one_store is None:
        best, savings = "split", ZERO
    elif split["total"] < one_store["total"]:
        best, savings = "split", one_store["total"] - split["total"]
    else:
        best, savings = "one_store", split["total"] - one_store["total"]

    return {
        "unavailable_product_ids": unavailable,
        "one_store": one_store,
        "split": split,
        "best": best,
        "savings": savings,
    }


# Up to this many stores, best_split tries every combination (2^12 = 4096, fast).
MAX_STORES_TO_COMBINE = 12


def split_option(available, stores, store_ids):
    """Buy each product in the cheapest of these stores (the lower store id wins a tie).

    Returns the option with the shape of schemas.SplitOption. Only the stores that get at
    least one product are in it, and each charges its own shipping on its own subtotal.
    """
    parts = {}
    for product_id, quantity, store_prices in available:
        sellers = [sid for sid in store_ids if sid in store_prices]
        store_id = min(sellers, key=lambda sid: (store_prices[sid], sid))
        part = parts.setdefault(store_id, {"product_ids": [], "subtotal": ZERO})
        part["product_ids"].append(product_id)
        part["subtotal"] += store_prices[store_id] * quantity

    split_stores = [
        {
            "store_id": store_id,
            "store_name": stores[store_id]["name"],
            "product_ids": parts[store_id]["product_ids"],
            "subtotal": parts[store_id]["subtotal"],
            "shipping": shipping_for(stores[store_id], parts[store_id]["subtotal"]),
        }
        for store_id in sorted(parts)
    ]
    subtotal = sum((s["subtotal"] for s in split_stores), ZERO)
    shipping = sum((s["shipping"] for s in split_stores), ZERO)
    return {
        "stores": split_stores,
        "subtotal": subtotal,
        "shipping": shipping,
        "total": subtotal + shipping,
    }


def best_split(available, stores):
    """The cheapest split of the list across 2 or more stores, shipping included.

    Buying each product where it is cheapest is not always cheapest overall: every extra
    store adds its shipping. So this tries every combination of the stores that sell
    something, buys each product in the cheapest store of the combination, and keeps the
    lowest total (then the fewest stores, then the lowest store ids). Combinations where a
    store gets no product are the same as a smaller one, so they count as that one.
    When no split uses 2 stores (one store is cheapest for everything), the answer is that
    store alone, as before. With more than MAX_STORES_TO_COMBINE stores it falls back to the
    cheapest store per product.
    """
    sellers = sorted({sid for _, _, store_prices in available for sid in store_prices})
    if len(sellers) > MAX_STORES_TO_COMBINE:
        return split_option(available, stores, sellers)

    options = {}
    for size in range(1, len(sellers) + 1):
        for combination in itertools.combinations(sellers, size):
            # Every product needs a store in the combination that sells it.
            if not all(any(sid in sp for sid in combination) for _, _, sp in available):
                continue
            option = split_option(available, stores, combination)
            used = tuple(s["store_id"] for s in option["stores"])
            options[used] = option

    def rank(item):
        used, option = item
        return (option["total"], len(used), used)

    real_splits = [item for item in options.items() if len(item[0]) >= 2]
    return min(real_splits or options.items(), key=rank)[1]


def cheapest_basket_of_list(shopping_list, get_latest_prices, get_stores):
    """The cheapest basket of a stored list, asking prices and stores for the data."""
    items = [(item.product_id, item.quantity) for item in shopping_list.items]
    if not items:
        result = cheapest_basket([], {}, {})
    else:
        stores = get_stores()
        prices = {product_id: get_latest_prices(product_id) for product_id, _ in items}
        result = cheapest_basket(items, prices, stores)
    return {"list_id": shopping_list.id, "name": shopping_list.name, **result}
