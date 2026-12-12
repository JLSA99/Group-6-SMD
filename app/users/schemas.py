"""Shapes of the data the users API receives and returns (Pydantic).

"Create" classes: what the client sends in a POST.
"Out" classes: what the API returns. UserOut never includes the password.
Decimal amounts are returned as strings in JSON ("999.00").
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def as_utc(value):
    """Return the timestamp in UTC, so JSON always ends in "Z".

    SQLite loses the time zone (we store UTC); PostgreSQL keeps it.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]

# ---------- Users ----------


# Simple check: something@something.something
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class UserCreate(BaseModel):
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN)
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)


class UserUpdate(BaseModel):
    """PATCH: only the fields sent are changed."""

    email: str | None = Field(default=None, max_length=255, pattern=EMAIL_PATTERN)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    # Needed to change the email or the password.
    current_password: str | None = Field(default=None, max_length=128)


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    created_at: UtcDatetime


class AuthOut(UserOut):
    """What sign-up and login return: the user plus the token to send in every request."""

    token: str


# ---------- Price alerts ----------


class PriceAlertCreate(BaseModel):
    user_id: int
    product_id: int
    target_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)


class PriceAlertUpdate(BaseModel):
    """PATCH: only the fields sent are changed. For another product, create a new alert."""

    target_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool | None = None


class PriceAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    product_id: int
    target_price: Decimal
    currency: str
    is_active: bool
    created_at: UtcDatetime


class AlertStatusOut(BaseModel):
    """An alert next to the current lowest price of its product (from prices)."""

    alert_id: int
    user_id: int
    product_id: int
    target_price: Decimal
    currency: str
    # None while the product has no prices yet.
    current_price: Decimal | None
    store_id: int | None
    observed_at: UtcDatetime | None
    # How far the product is from the target: current price - target price.
    # Zero or negative means the target is reached.
    difference: Decimal | None
    triggered: bool
