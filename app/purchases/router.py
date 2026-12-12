"""Routes of the purchases module, all under /api/purchases.

Every route needs a user_id, and only finds records of that user.
Every route also needs the login token (app/security.py): 401 without it,
403 when the user_id is not the signed-in user's.
"""

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.purchases import prices_client, schemas, service
from app.security import check_user, current_user_id

router = APIRouter(prefix="/api/purchases", tags=["purchases"])


# ---------- Purchases ----------


@router.post("", response_model=schemas.PurchaseOut, status_code=201)
def create_purchase(
    data: schemas.PurchaseCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, data.user_id)
    return service.create_purchase(db, data)


@router.get("", response_model=list[schemas.PurchaseOut])
def list_purchases(
    user_id: int,
    month: str | None = Query(default=None, pattern=schemas.MONTH_PATTERN),
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    # /api/purchases?user_id=1&month=2026-12 -> the purchases of that month, newest first
    return service.list_purchases(db, user_id, month)


@router.delete("", status_code=204)
def delete_all_of_user(
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # For deleting an account: removes every purchase and budget of the user.
    check_user(me, user_id)
    service.delete_all_of_user(db, user_id)


# ---------- Summary of a month (asks prices) ----------


def get_average_price_lookup():
    """How purchases gets the average price of a product. Tests replace it with fake prices."""
    return prices_client.get_average_price


def get_today():
    """Today's date in UTC, for the forecast of the month. Tests replace it."""
    return datetime.now(timezone.utc).date()


@router.get("/summary", response_model=schemas.SummaryOut)
def month_summary(
    user_id: int,
    month: str = Query(pattern=schemas.MONTH_PATTERN),
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
    get_average_price=Depends(get_average_price_lookup),
    today: date = Depends(get_today),
):
    check_user(me, user_id)
    # /api/purchases/summary?user_id=1&month=2026-12
    # -> { saved, spent, budget, currency, prices_available, forecast, over_budget_forecast }
    return service.month_summary(db, user_id, month, get_average_price, today)


# ---------- Budgets ----------


@router.post("/budgets", response_model=schemas.BudgetOut, status_code=201)
def create_budget(
    data: schemas.BudgetCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, data.user_id)
    # One budget per user and month.
    if service.get_budget_of_month(db, data.user_id, data.month) is not None:
        raise HTTPException(status_code=409, detail="There is already a budget for this month")
    try:
        return service.create_budget(db, data)
    except IntegrityError as error:
        # Two requests at the same time: the unique constraint of the table caught the second.
        db.rollback()
        raise HTTPException(
            status_code=409, detail="There is already a budget for this month"
        ) from error


@router.get("/budgets", response_model=list[schemas.BudgetOut])
def list_budgets(
    user_id: int,
    month: str | None = Query(default=None, pattern=schemas.MONTH_PATTERN),
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    # /api/purchases/budgets?user_id=1&month=2026-12 -> the budget of that month (0 or 1)
    return service.list_budgets(db, user_id, month)


def budget_or_404(db, user_id, budget_id):
    budget = service.get_budget(db, user_id, budget_id)
    if budget is None:
        raise HTTPException(status_code=404, detail="Budget not found")
    return budget


@router.get("/budgets/{budget_id:int}", response_model=schemas.BudgetOut)
def read_budget(
    budget_id: int,
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    return budget_or_404(db, user_id, budget_id)


@router.patch("/budgets/{budget_id:int}", response_model=schemas.BudgetOut)
def update_budget(
    budget_id: int,
    user_id: int,
    data: schemas.BudgetUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    return service.update_budget(db, budget_or_404(db, user_id, budget_id), data)


@router.delete("/budgets/{budget_id:int}", status_code=204)
def delete_budget(
    budget_id: int,
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    service.delete_budget(db, budget_or_404(db, user_id, budget_id))


# ---------- One purchase ----------
# Last, and only for numbers ({purchase_id:int}), so /summary and /budgets are
# never read as a purchase id.


def purchase_or_404(db, user_id, purchase_id):
    purchase = service.get_purchase(db, user_id, purchase_id)
    if purchase is None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    return purchase


@router.get("/{purchase_id:int}", response_model=schemas.PurchaseOut)
def read_purchase(
    purchase_id: int,
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    return purchase_or_404(db, user_id, purchase_id)


@router.patch("/{purchase_id:int}", response_model=schemas.PurchaseOut)
def update_purchase(
    purchase_id: int,
    user_id: int,
    data: schemas.PurchaseUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    return service.update_purchase(db, purchase_or_404(db, user_id, purchase_id), data)


@router.delete("/{purchase_id:int}", status_code=204)
def delete_purchase(
    purchase_id: int,
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    service.delete_purchase(db, purchase_or_404(db, user_id, purchase_id))
