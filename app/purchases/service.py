"""Logic of the purchases module (no HTTP here; the router handles that).

Every function takes a user_id, so a user can only see and change their own records.
"""

import calendar
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.purchases import models, schemas
from app.purchases.prices_client import PricesUnavailable

CURRENCY = "EUR"
ZERO = Decimal("0.00")


def month_range(month):
    """First moment of the month and first moment of the next one, in UTC."""
    year, number = (int(part) for part in month.split("-"))
    start = datetime(year, number, 1, tzinfo=timezone.utc)
    if number == 12:
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end = datetime(year, number + 1, 1, tzinfo=timezone.utc)
    return start, end


# ---------- Purchases ----------


def create_purchase(db: Session, data: schemas.PurchaseCreate):
    new_purchase = models.Purchase(
        user_id=data.user_id,
        product_id=data.product_id,
        store_id=data.store_id,
        price_paid=data.price_paid,
        currency=data.currency,
    )
    if data.purchased_at is not None:
        new_purchase.purchased_at = data.purchased_at
    db.add(new_purchase)
    db.commit()
    db.refresh(new_purchase)
    return new_purchase


def list_purchases(db: Session, user_id, month=None):
    """The purchases of a user, newest first. With a month, only the ones made in it."""
    query = db.query(models.Purchase).filter(models.Purchase.user_id == user_id)
    if month is not None:
        start, end = month_range(month)
        query = query.filter(
            models.Purchase.purchased_at >= start, models.Purchase.purchased_at < end
        )
    return query.order_by(models.Purchase.purchased_at.desc(), models.Purchase.id.desc()).all()


def get_purchase(db: Session, user_id, purchase_id):
    return (
        db.query(models.Purchase)
        .filter(models.Purchase.id == purchase_id, models.Purchase.user_id == user_id)
        .first()
    )


def update_purchase(db: Session, purchase, data: schemas.PurchaseUpdate):
    """Change only the fields that were sent (and are not empty)."""
    if data.product_id is not None:
        purchase.product_id = data.product_id
    if data.store_id is not None:
        purchase.store_id = data.store_id
    if data.price_paid is not None:
        purchase.price_paid = data.price_paid
    if data.purchased_at is not None:
        purchase.purchased_at = data.purchased_at
    db.commit()
    db.refresh(purchase)
    return purchase


def delete_purchase(db: Session, purchase):
    db.delete(purchase)
    db.commit()


# ---------- Budgets ----------


def create_budget(db: Session, data: schemas.BudgetCreate):
    new_budget = models.Budget(
        user_id=data.user_id,
        month=data.month,
        amount=data.amount,
        currency=data.currency,
    )
    db.add(new_budget)
    db.commit()
    db.refresh(new_budget)
    return new_budget


def list_budgets(db: Session, user_id, month=None):
    query = db.query(models.Budget).filter(models.Budget.user_id == user_id)
    if month is not None:
        query = query.filter(models.Budget.month == month)
    return query.order_by(models.Budget.month.desc()).all()


def get_budget(db: Session, user_id, budget_id):
    return (
        db.query(models.Budget)
        .filter(models.Budget.id == budget_id, models.Budget.user_id == user_id)
        .first()
    )


def get_budget_of_month(db: Session, user_id, month):
    return (
        db.query(models.Budget)
        .filter(models.Budget.user_id == user_id, models.Budget.month == month)
        .first()
    )


def update_budget(db: Session, budget, data: schemas.BudgetUpdate):
    if data.amount is not None:
        budget.amount = data.amount
    db.commit()
    db.refresh(budget)
    return budget


def delete_budget(db: Session, budget):
    db.delete(budget)
    db.commit()


def delete_all_of_user(db: Session, user_id):
    """Delete every purchase and budget of a user, when the account is deleted."""
    db.query(models.Purchase).filter(models.Purchase.user_id == user_id).delete()
    db.query(models.Budget).filter(models.Budget.user_id == user_id).delete()
    db.commit()


# ---------- Summary of a month ----------


def month_summary(db: Session, user_id, month, get_average_price, today=None):
    """What a user spent and saved in a month, and the budget of that month.

    spent: the sum of the prices paid.
    saved: for each purchase, the 30-day average market price minus the price paid, added up.
    `get_average_price(product_id)` asks the prices module (see prices_client.py). It returns
    the average price, or None if the product has no prices yet (that purchase adds 0).
    If prices cannot be reached, saved is 0.00 and prices_available is False.
    """
    purchases = list_purchases(db, user_id, month)
    spent = sum((purchase.price_paid for purchase in purchases), ZERO)
    budget = get_budget_of_month(db, user_id, month)
    budget_amount = budget.amount if budget is not None else ZERO

    try:
        saved = total_saved(purchases, get_average_price)
        prices_available = True
    except PricesUnavailable:
        saved = ZERO
        prices_available = False

    return {
        "saved": saved,
        "spent": spent,
        "budget": budget_amount,
        "currency": CURRENCY,
        "prices_available": prices_available,
        **forecast_of_month(spent, budget_amount, month, today),
    }


def forecast_of_month(spent, budget, month, today=None):
    """What the month will have cost if the user keeps buying at the same pace.

    Current month: spent / days gone by (today included) * days in the month.
    Past month: what was spent, since it is over. Future month: what is already
    recorded for it. over_budget_forecast is only True when there is a budget.
    """
    today = today or datetime.now(timezone.utc).date()
    year, number = (int(part) for part in month.split("-"))
    days_in_month = calendar.monthrange(year, number)[1]
    if (today.year, today.month) == (year, number):
        forecast = (spent * days_in_month / today.day).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        forecast = spent
    return {
        "forecast": forecast,
        "over_budget_forecast": budget > ZERO and forecast > budget,
    }


def total_saved(purchases, get_average_price):
    """Sum of (average market price - price paid) over the purchases."""
    average_by_product = {}  # ask prices only once per product
    saved = ZERO
    for purchase in purchases:
        if purchase.product_id not in average_by_product:
            average_by_product[purchase.product_id] = get_average_price(purchase.product_id)
        average = average_by_product[purchase.product_id]
        if average is not None:
            saved += average - purchase.price_paid
    return saved
