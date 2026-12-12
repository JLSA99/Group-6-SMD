"""Routes of the users module, all under /api/users.

Sign-up and login are open. Everything else needs the token they return
("Authorization: Bearer <token>", see app/security.py) and only gives access to the
signed-in user's own data: 401 without a valid token, 403 for another user's data.
"""

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import check_user, create_token, current_user_id
from app.users import account_data_client, prices_client, products_client, schemas, service

router = APIRouter(prefix="/api/users", tags=["users"])


# ---------- Users ----------


def with_token(user):
    """The user as the API returns it after sign-up or login: with their token."""
    return {**schemas.UserOut.model_validate(user).model_dump(), "token": create_token(user.id)}


@router.post("", response_model=schemas.AuthOut, status_code=201)
def create_user(data: schemas.UserCreate, db: Session = Depends(get_db)):
    # Two users cannot have the same email.
    if service.get_user_by_email(db, data.email) is not None:
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    return with_token(service.create_user(db, data))


@router.get("", response_model=list[schemas.UserOut])
def list_users(me: int = Depends(current_user_id), db: Session = Depends(get_db)):
    # Nobody can list the other users (their emails are personal data): only yourself.
    user = service.get_user(db, me)
    return [user] if user is not None else []


@router.post("/login", response_model=schemas.AuthOut)
def login(data: schemas.LoginIn, db: Session = Depends(get_db)):
    # The same message for a wrong email and a wrong password, so nobody can find out
    # which emails have an account.
    user = service.authenticate(db, data.email, data.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return with_token(user)


# ---------- Price alerts ----------


def product_exists_lookup():
    """How users asks products if a product exists. Tests replace it with a fake."""
    return products_client.product_exists


@router.post("/alerts", response_model=schemas.PriceAlertOut, status_code=201)
def create_alert(
    data: schemas.PriceAlertCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
    product_exists=Depends(product_exists_lookup),
):
    check_user(me, data.user_id)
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
def list_alerts(
    user_id: int | None = None,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # /api/users/alerts?user_id=1. Without user_id, the alerts of the signed-in user.
    if user_id is not None:
        check_user(me, user_id)
    return service.list_alerts(db, me)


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
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
    get_lowest_offer=Depends(get_lowest_offer_lookup),
):
    # /api/users/alerts/status?user_id=1 -> every active alert and how far it is from its target
    check_user(me, user_id)
    return alert_status_or_error(db, user_id, get_lowest_offer)


@router.get("/alerts/triggered", response_model=list[schemas.AlertStatusOut])
def alerts_triggered(
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
    get_lowest_offer=Depends(get_lowest_offer_lookup),
):
    # /api/users/alerts/triggered?user_id=1 -> only the alerts whose target is reached
    check_user(me, user_id)
    statuses = alert_status_or_error(db, user_id, get_lowest_offer)
    return [status for status in statuses if status["triggered"]]


# ---------- One price alert ----------
# After /alerts/status and /alerts/triggered, and only for numbers ({alert_id:int}),
# so those two words are never read as an alert id.


def alert_or_404(db, alert_id, me):
    alert = service.get_alert(db, alert_id)
    # Another user's alert is also a 404, so nobody can find out which alert ids exist.
    if alert is None or alert.user_id != me:
        raise HTTPException(status_code=404, detail="Price alert not found")
    return alert


@router.get("/alerts/{alert_id:int}", response_model=schemas.PriceAlertOut)
def read_alert(alert_id: int, me: int = Depends(current_user_id), db: Session = Depends(get_db)):
    return alert_or_404(db, alert_id, me)


@router.patch("/alerts/{alert_id:int}", response_model=schemas.PriceAlertOut)
def update_alert(
    alert_id: int,
    data: schemas.PriceAlertUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # For example {"target_price": "4.50"} or {"is_active": false} to pause it.
    return service.update_alert(db, alert_or_404(db, alert_id, me), data)


@router.delete("/alerts/{alert_id:int}", status_code=204)
def delete_alert(alert_id: int, me: int = Depends(current_user_id), db: Session = Depends(get_db)):
    service.delete_alert(db, alert_or_404(db, alert_id, me))


# ---------- One user ----------
# Last, and only for numbers ({user_id:int}), so /api/users/alerts and
# /api/users/login are never read as a user id.


def user_or_404(db, user_id):
    user = service.get_user(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/{user_id:int}", response_model=schemas.UserOut)
def read_user(user_id: int, me: int = Depends(current_user_id), db: Session = Depends(get_db)):
    check_user(me, user_id)
    return user_or_404(db, user_id)


@router.patch("/{user_id:int}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    data: schemas.UserUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    user = user_or_404(db, user_id)
    # A new email or password takes over the account, so the token alone is not enough.
    new_email = data.email is not None and data.email.lower() != user.email
    if new_email or data.password is not None:
        current = data.current_password or ""
        if not service.check_password(current, user.password_hash):
            raise HTTPException(status_code=403, detail="The current password is missing or wrong")
    # The new email cannot belong to another user.
    if data.email is not None:
        owner = service.get_user_by_email(db, data.email)
        if owner is not None and owner.id != user.id:
            raise HTTPException(status_code=409, detail="A user with this email already exists")
    return service.update_user(db, user, data)


def account_data_remover():
    """How users removes the user's data in other modules. Tests replace it with a fake."""
    return account_data_client.delete_account_data


@router.delete("/{user_id:int}", status_code=204)
def delete_user(
    user_id: int,
    me: int = Depends(current_user_id),
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
    delete_account_data=Depends(account_data_remover),
):
    # Deletes the account, its price alerts and, through their API, the user's
    # purchases, budgets and shopping lists.
    check_user(me, user_id)
    user = user_or_404(db, user_id)
    # The other modules go first: if one fails, the account stays and the user can try
    # again (with the account already gone, nobody could delete what is left).
    try:
        delete_account_data(user.id, authorization)
    except account_data_client.AccountDataUnavailable as error:
        raise HTTPException(
            status_code=503, detail="The account was not deleted. Try again in a moment"
        ) from error
    service.delete_user(db, user)
