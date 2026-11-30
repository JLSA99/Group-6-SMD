"""Shapes of the data the users API receives and returns (Pydantic).

"Create" classes: what the client sends in a POST.
"Out" classes: what the API returns. UserOut never includes the password.
Decimal amounts are returned as strings in JSON ("999.00").
"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

# ---------- Users ----------


class UserCreate(BaseModel):
    # Simple check: something@something.something
    email: str = Field(max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    created_at: datetime


# ---------- Price alerts ----------


class PriceAlertCreate(BaseModel):
    user_id: int
    product_id: int
    target_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)


class PriceAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    product_id: int
    target_price: Decimal
    currency: str
    is_active: bool
    created_at: datetime
