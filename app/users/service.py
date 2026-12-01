"""Logic of the users module (no HTTP here; the router handles that)."""

import hashlib
import hmac
import secrets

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
    return db.query(models.User).all()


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
    return query.all()
