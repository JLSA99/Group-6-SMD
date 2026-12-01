"""Routes of the users module, all under /api/users."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.users import prices_client, schemas, service

router = APIRouter(prefix="/api/users", tags=["users"])


# ---------- Users ----------


@router.post("", response_model=schemas.UserOut, status_code=201)
def create_user(data: schemas.UserCreate, db: Session = Depends(get_db)):
    # Two users cannot have the same email.
    if service.get_user_by_email(db, data.email) is not None:
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    return service.create_user(db, data)


@router.get("", response_model=list[schemas.UserOut])
def list_users(db: Session = Depends(get_db)):
    return service.list_users(db)


# ---------- Price alerts ----------


@router.post("/alerts", response_model=schemas.PriceAlertOut, status_code=201)
def create_alert(data: schemas.PriceAlertCreate, db: Session = Depends(get_db)):
    # An alert needs an existing user.
    if service.get_user(db, data.user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
    return service.create_alert(db, data)


@router.get("/alerts", response_model=list[schemas.PriceAlertOut])
def list_alerts(user_id: int | None = None, db: Session = Depends(get_db)):
    # Optional filter: /api/users/alerts?user_id=1
    return service.list_alerts(db, user_id)


# ---------- Alerts against the current lowest price (asks prices) ----------


def get_lowest_offer_lookup():
    """How users gets the lowest price of a product. Tests replace it with fake prices."""
    return prices_client.get_lowest_offer


def alert_status_or_error(db, user_id, get_lowest_offer):
    if service.get_user(db, user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
    try:
        return service.alert_status(db, user_id, get_lowest_offer)
    except prices_client.PricesUnavailable as error:
        raise HTTPException(status_code=503, detail="Prices are not available right now") from error


@router.get("/alerts/status", response_model=list[schemas.AlertStatusOut])
def alerts_status(
    user_id: int,
    db: Session = Depends(get_db),
    get_lowest_offer=Depends(get_lowest_offer_lookup),
):
    # /api/users/alerts/status?user_id=1 -> every active alert and how far it is from its target
    return alert_status_or_error(db, user_id, get_lowest_offer)


@router.get("/alerts/triggered", response_model=list[schemas.AlertStatusOut])
def alerts_triggered(
    user_id: int,
    db: Session = Depends(get_db),
    get_lowest_offer=Depends(get_lowest_offer_lookup),
):
    # /api/users/alerts/triggered?user_id=1 -> only the alerts whose target is reached
    statuses = alert_status_or_error(db, user_id, get_lowest_offer)
    return [status for status in statuses if status["triggered"]]
