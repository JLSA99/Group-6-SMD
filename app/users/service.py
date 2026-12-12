"""Logic of the users module (no HTTP here; the router handles that)."""

import hashlib
import hmac
import secrets

from sqlalchemy import true
from sqlalchemy.orm import Session

from app.users import models, schemas

# ---------- Passwords ----------

HASH_ITERATIONS = 200_000


def hash_password(password):
    """Return "salt$hash". A random salt makes equal passwords look different."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), HASH_ITERATIONS)
    return salt + "$" + digest.hex()


def check_password(password, stored_hash):
    """True if the password matches the stored "salt$hash"."""
    salt, expected = stored_hash.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), HASH_ITERATIONS)
    return hmac.compare_digest(digest.hex(), expected)


# ---------- Users ----------


def get_user(db: Session, user_id):
    return db.get(models.User, user_id)


def get_user_by_email(db: Session, email):
    return db.query(models.User).filter(models.User.email == email.lower()).first()


def create_user(db: Session, data: schemas.UserCreate):
    new_user = models.User(
        email=data.email.lower(),
        name=data.name,
        password_hash=hash_password(data.password),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def list_users(db: Session):
    return db.query(models.User).order_by(models.User.id).all()


def authenticate(db: Session, email, password):
    """The user with this email and password, or None if either is wrong."""
    user = get_user_by_email(db, email)
    if user is None or not check_password(password, user.password_hash):
        return None
    return user


def update_user(db: Session, user, data: schemas.UserUpdate):
    """Change only the fields that were sent (and are not empty)."""
    if data.email is not None:
        user.email = data.email.lower()
    if data.name is not None:
        user.name = data.name
    if data.password is not None:
        user.password_hash = hash_password(data.password)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user):
    """Delete a user and their price alerts (the alerts cannot exist without the user)."""
    db.query(models.PriceAlert).filter(models.PriceAlert.user_id == user.id).delete()
    db.delete(user)
    db.commit()


# ---------- Price alerts ----------


def create_alert(db: Session, data: schemas.PriceAlertCreate):
    new_alert = models.PriceAlert(
        user_id=data.user_id,
        product_id=data.product_id,
        target_price=data.target_price,
        currency=data.currency.upper(),
    )
    db.add(new_alert)
    db.commit()
    db.refresh(new_alert)
    return new_alert


def list_alerts(db: Session, user_id=None):
    query = db.query(models.PriceAlert)
    if user_id is not None:
        query = query.filter(models.PriceAlert.user_id == user_id)
    return query.order_by(models.PriceAlert.id).all()


def get_alert(db: Session, alert_id):
    return db.get(models.PriceAlert, alert_id)


def update_alert(db: Session, alert, data: schemas.PriceAlertUpdate):
    """Change only the fields that were sent (and are not empty)."""
    if data.target_price is not None:
        alert.target_price = data.target_price
    if data.currency is not None:
        alert.currency = data.currency.upper()
    if data.is_active is not None:
        alert.is_active = data.is_active
    db.commit()
    db.refresh(alert)
    return alert


def delete_alert(db: Session, alert):
    db.delete(alert)
    db.commit()


# ---------- Alerts against the current lowest price ----------


def active_alerts_query(db: Session, user_id):
    """The alerts of a user that are not paused."""
    # == true(), not .is_(True): that one becomes "IS 1", which Azure SQL (SQL Server) refuses.
    return (
        db.query(models.PriceAlert)
        .filter(models.PriceAlert.user_id == user_id, models.PriceAlert.is_active == true())
        .order_by(models.PriceAlert.id)
    )


def alert_status(db: Session, user_id, get_lowest_offer):
    """Each active alert of a user next to the current lowest price of its product.

    `get_lowest_offer(product_id)` asks the prices module (see prices_client.py) and
    returns the cheapest current offer, or None if the product has no prices yet.
    An alert is triggered when that price is at or below the target, in the same currency.
    """
    alerts = active_alerts_query(db, user_id).all()

    lowest_by_product = {}  # ask prices only once per product
    result = []
    for alert in alerts:
        if alert.product_id not in lowest_by_product:
            lowest_by_product[alert.product_id] = get_lowest_offer(alert.product_id)
        offer = lowest_by_product[alert.product_id]

        status = {
            "alert_id": alert.id,
            "user_id": alert.user_id,
            "product_id": alert.product_id,
            "target_price": alert.target_price,
            "currency": alert.currency,
            "current_price": None,
            "store_id": None,
            "observed_at": None,
            "difference": None,
            "triggered": False,
        }
        # Prices in another currency cannot be compared with the target.
        if offer is not None and offer.get("currency", "EUR") == alert.currency:
            status["current_price"] = offer["price"]
            status["store_id"] = offer.get("store_id")
            status["observed_at"] = offer.get("observed_at")
            status["difference"] = offer["price"] - alert.target_price
            status["triggered"] = offer["price"] <= alert.target_price
        result.append(status)
    return result
