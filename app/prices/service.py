"""Logic of the prices module (no HTTP here; the router handles that).

The "current" price of a store is its most recent reading of the product.
The "lowest" price is the cheapest current price across all stores.
All prices are assumed to be in the same currency (EUR).
"""

from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.prices import models, schemas
from app.prices.schemas import as_utc

CENT = Decimal("0.01")


def to_cents(value):
    """Round a Decimal to 2 decimals, the way money is usually rounded."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


# ---------- Price offers ----------


def create_offer(db: Session, data: schemas.PriceOfferCreate):
    new_offer = models.PriceOffer(
        product_id=data.product_id,
        store_id=data.store_id,
        price=data.price,
        currency=data.currency.upper(),
        url=data.url,
    )
    if data.observed_at is not None:
        new_offer.observed_at = data.observed_at
    db.add(new_offer)
    db.commit()
    db.refresh(new_offer)
    return new_offer


def list_offers(db: Session, product_id=None, store_id=None):
    """All readings, oldest first, so the list reads as a price history."""
    query = db.query(models.PriceOffer)
    if product_id is not None:
        query = query.filter(models.PriceOffer.product_id == product_id)
    if store_id is not None:
        query = query.filter(models.PriceOffer.store_id == store_id)
    return query.order_by(models.PriceOffer.observed_at, models.PriceOffer.id).all()


def get_offer(db: Session, offer_id):
    """One reading by its id, or None if it does not exist."""
    return db.get(models.PriceOffer, offer_id)


def update_offer(db: Session, offer: models.PriceOffer, data: schemas.PriceOfferUpdate):
    """Correct a reading: change only the fields the client sent."""
    changes = data.model_dump(exclude_unset=True)
    if "currency" in changes:
        changes["currency"] = changes["currency"].upper()
    for field, value in changes.items():
        setattr(offer, field, value)
    db.commit()
    db.refresh(offer)
    return offer


def delete_offer(db: Session, offer: models.PriceOffer):
    """Remove a wrong reading. The lowest price and the stats no longer count it."""
    db.delete(offer)
    db.commit()


# ---------- Lowest price ----------


def latest_per_store(offers, until):
    """For each store, its most recent reading at or before `until`.

    `offers` must be sorted oldest first, so a later reading replaces an earlier one.
    """
    latest = {}
    for offer in offers:
        if as_utc(offer.observed_at) <= until:
            latest[offer.store_id] = offer
    return list(latest.values())


def lowest_of(offers):
    """The cheapest offer of the list (None if the list is empty)."""
    if not offers:
        return None
    return min(offers, key=lambda offer: offer.price)


def lowest_offer(db: Session, product_id):
    """The cheapest current offer of a product, or None if it has no prices."""
    offers = list_offers(db, product_id=product_id)
    now = datetime.now(timezone.utc)
    return lowest_of(latest_per_store(offers, now))


# ---------- Price history ----------


def price_stats(db: Session, product_id, days=30):
    """Lowest price now, and min / max / average and % change over the last `days` days.

    Returns None if the product has no prices at all.
    """
    offers = list_offers(db, product_id=product_id)
    if not offers:
        return None

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    current = lowest_of(latest_per_store(offers, now))

    in_period = [offer for offer in offers if as_utc(offer.observed_at) >= start]
    # No new readings in the period: the current prices are still the valid ones.
    prices = [offer.price for offer in in_period] or [current.price]

    # Lowest price at the start of the period. If no store had a price yet,
    # use the first readings inside the period instead.
    at_start = lowest_of(latest_per_store(offers, start))
    if at_start is None:
        first_time = as_utc(in_period[0].observed_at)
        at_start = lowest_of(latest_per_store(offers, first_time))

    change_percent = to_cents((current.price - at_start.price) / at_start.price * 100)
    best = best_price_over_time(offers, in_period, start, now)

    return schemas.PriceStats(
        product_id=product_id,
        days=days,
        offers_count=len(in_period),
        current_lowest=current.price,
        min=min(prices),
        max=max(prices),
        average=to_cents(sum(prices) / len(prices)),
        change_percent=change_percent,
        lowest_min=min(price for _, price in best),
        lowest_max=max(price for _, price in best),
        lowest_average=time_weighted_average(best, now),
    )


def best_price_over_time(offers, in_period, start, now):
    """The best price (cheapest current offer) at the start of the period and after each
    reading in it, as [(moment, price)], oldest first.

    A store's price stays valid until its next reading, so this is the price a shopper
    could have paid at each moment. Without a price at the start, it begins at the first reading.
    """
    points = []
    at_start = lowest_of(latest_per_store(offers, start))
    if at_start is not None:
        points.append((start, at_start.price))
    for offer in in_period:
        moment = as_utc(offer.observed_at)
        points.append((moment, lowest_of(latest_per_store(offers, moment)).price))
    if not points:  # no reading in the period and none before it
        points.append((now, lowest_of(latest_per_store(offers, now)).price))
    return points


def time_weighted_average(points, now):
    """Average of a price that holds from each point until the next one (the last until now).

    Example: 10.00 for 10 days, then 8.00 for 20 days -> (100 + 160) / 30 = 8.67.
    """
    total_seconds = (now - points[0][0]).total_seconds()
    if total_seconds <= 0:
        return to_cents(points[-1][1])
    weighted = Decimal(0)
    for (moment, price), (next_moment, _) in zip(points, points[1:] + [(now, None)]):
        weighted += price * Decimal((next_moment - moment).total_seconds())
    return to_cents(weighted / Decimal(total_seconds))
