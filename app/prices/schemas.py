"""Shapes of the data the prices API receives and returns (Pydantic)."""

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


class PriceOfferCreate(BaseModel):
    product_id: int
    store_id: int
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    url: str | None = None


class PriceOfferOut(PriceOfferCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    observed_at: UtcDatetime
