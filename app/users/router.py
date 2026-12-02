"""Routes of the users module, all under /api/users."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.users import prices_client, products_client, schemas, service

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


@router.post("/login", response_model=schemas.UserOut)
def login(data: schemas.LoginIn, db: Session = Depends(get_db)):
    # The same message for a wrong email and a wrong password, so nobody can find out
    # which emails have an account.
    user = service.authenticate(db, data.email, data.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return user


# ---------- Price alerts ----------


def product_exists_lookup():
    """How users asks products if a product exists. Tests replace it with a fake."""
    return products_client.product_exists


@router.post("/alerts", response_model=schemas.PriceAlertOut, status_code=201)
def create_alert(
    data: schemas.PriceAlertCreate,
    db: Session = Depends(get_db),
    product_exists=Depends(product_exists_lookup),
):
    # An alert needs an existing user...
    if service.get_user(db, data.user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
    # ...and an existing product, which only the products module can tell (through its API).
    try:
        found = product_exists(data.product_id)
    except products_client.ProductsUnavailable as error:
        raise HTTPException(
            status_code=503, detail="Products are not available right now"
        ) from error
    if not found:
        raise HTTPException(status_code=404, detail="Product not found")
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


# ---------- One price alert ----------
# After /alerts/status and /alerts/triggered, and only for numbers ({alert_id:int}),
# so those two words are never read as an alert id.


def alert_or_404(db, alert_id):
    alert = service.get_alert(db, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Price alert not found")
    return alert


@router.get("/alerts/{alert_id:int}", response_model=schemas.PriceAlertOut)
def read_alert(alert_id: int, db: Session = Depends(get_db)):
    return alert_or_404(db, alert_id)


@router.patch("/alerts/{alert_id:int}", response_model=schemas.PriceAlertOut)
def update_alert(alert_id: int, data: schemas.PriceAlertUpdate, db: Session = Depends(get_db)):
    # For example {"target_price": "4.50"} or {"is_active": false} to pause it.
    return service.update_alert(db, alert_or_404(db, alert_id), data)


@router.delete("/alerts/{alert_id:int}", status_code=204)
def delete_alert(alert_id: int, db: Session = Depends(get_db)):
    service.delete_alert(db, alert_or_404(db, alert_id))


# ---------- One user ----------
# Last, and only for numbers ({user_id:int}), so /api/users/alerts and
# /api/users/login are never read as a user id.


def user_or_404(db, user_id):
    user = service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/{user_id:int}", response_model=schemas.UserOut)
def read_user(user_id: int, db: Session = Depends(get_db)):
    return user_or_404(db, user_id)


@router.patch("/{user_id:int}", response_model=schemas.UserOut)
def update_user(user_id: int, data: schemas.UserUpdate, db: Session = Depends(get_db)):
    user = user_or_404(db, user_id)
    # The new email cannot belong to another user.
    if data.email is not None:
        owner = service.get_user_by_email(db, data.email)
        if owner is not None and owner.id != user.id:
            raise HTTPException(status_code=409, detail="A user with this email already exists")
    return service.update_user(db, user, data)


@router.delete("/{user_id:int}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    # Also deletes the user's price alerts.
    service.delete_user(db, user_or_404(db, user_id))
