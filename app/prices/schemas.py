"""Shapes of the data the prices API receives and returns (Pydantic).

"Create" classes: what the client sends in a POST.
"Out" classes: what the API returns.
Decimal amounts are returned as strings in JSON ("1.99").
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


def not_in_the_future(value):
    """A price can only be observed now or in the past."""
    if value is not None and value > datetime.now(timezone.utc):
        raise ValueError("observed_at cannot be in the future")
    return value


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]

# ---------- Price offers ----------


class PriceOfferCreate(BaseModel):
    product_id: int = Field(gt=0)
    store_id: int = Field(gt=0)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    url: str | None = Field(default=None, max_length=500)
    # When the price was seen in the store. Empty means "now".
    # The stores module sends it when it reads prices, and sample data uses it
    # to fill in the price history.
    observed_at: Annotated[UtcDatetime | None, AfterValidator(not_in_the_future)] = None


class PriceOfferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    store_id: int
    price: Decimal
    currency: str
    url: str | None
    observed_at: UtcDatetime


# ---------- Price history (calculated) ----------


class PriceStats(BaseModel):
    """Summary of a product's prices over the last `days` days, all stores together."""

    product_id: int
    days: int
    offers_count: int
    current_lowest: Decimal
    min: Decimal
    max: Decimal
    average: Decimal
    # Change of the lowest price from the start of the period until now, in %.
    # Negative means the product got cheaper.
    change_percent: Decimal
