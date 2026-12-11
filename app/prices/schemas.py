"""Shapes of the data the prices API receives and returns (Pydantic).

"Create" classes: what the client sends in a POST.
"Out" classes: what the API returns.
Decimal amounts are returned as strings in JSON ("1.99").
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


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
    product_id: int = Field(gt=0, le=2_147_483_647)
    store_id: int = Field(gt=0, le=2_147_483_647)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    # Three letters, like EUR: anything else would break the price formatting on the pages.
    currency: str = Field(default="EUR", pattern=r"^[A-Za-z]{3}$")
    url: str | None = Field(default=None, max_length=500)
    # When the price was seen in the store. Empty means "now".
    # The stores module sends it when it reads prices, and sample data uses it
    # to fill in the price history.
    observed_at: Annotated[UtcDatetime | None, AfterValidator(not_in_the_future)] = None


class PriceOfferUpdate(BaseModel):
    """A correction of one reading: only the fields sent change.

    product_id and store_id cannot change: a reading of another product or store
    is a new offer (POST), not a correction of this one.
    """

    price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    url: str | None = Field(default=None, max_length=500)  # null removes the link
    observed_at: Annotated[UtcDatetime | None, AfterValidator(not_in_the_future)] = None

    @model_validator(mode="after")
    def required_fields_are_not_emptied(self):
        # Sent as null, these would leave the reading without a price, currency or date.
        for field in ("price", "currency", "observed_at"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty")
        return self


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
    # The best price (cheapest store at each moment) over the period: lowest and highest
    # it was, and its time-weighted average. "Good time to buy" compares
    # current_lowest with lowest_average: like with like, not with every store's price.
    lowest_min: Decimal
    lowest_max: Decimal
    lowest_average: Decimal
