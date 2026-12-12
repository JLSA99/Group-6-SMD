"""Shapes of the data the purchases API receives and returns (Pydantic).

"Create" and "Update" classes: what the client sends.
"Out" classes: what the API returns.
Decimal amounts are returned as strings in JSON ("999.00").
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def as_utc(value):
    """Return the timestamp in UTC, so JSON always ends in "Z".

    A timestamp without a time zone is taken as UTC.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]

# A month as "YYYY-MM", with a year from 2000 to 2099 and a month from 01 to 12.
# Other years (9999-12, 0000-01) would break the month's date range, so they are a 422.
MONTH_PATTERN = r"^20\d{2}-(0[1-9]|1[0-2])$"

# For now every amount is in euros.
Currency = Literal["EUR"]

# An amount of money: more than zero, up to 12 digits, 2 of them after the point.
Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]

# ---------- Purchases ----------


class PurchaseCreate(BaseModel):
    user_id: int
    product_id: int
    store_id: int
    price_paid: Amount
    currency: Currency = "EUR"
    # If it is missing, the purchase is dated now.
    purchased_at: UtcDatetime | None = None


class PurchaseUpdate(BaseModel):
    """PATCH: only the fields sent are changed."""

    product_id: int | None = None
    store_id: int | None = None
    price_paid: Amount | None = None
    purchased_at: UtcDatetime | None = None


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    product_id: int
    store_id: int
    price_paid: Decimal
    currency: str
    purchased_at: UtcDatetime
    created_at: UtcDatetime


# ---------- Budgets ----------


class BudgetCreate(BaseModel):
    user_id: int
    month: str = Field(pattern=MONTH_PATTERN)
    amount: Amount
    currency: Currency = "EUR"


class BudgetUpdate(BaseModel):
    """PATCH: only the amount changes. For another month, create another budget."""

    amount: Amount | None = None


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    month: str
    amount: Decimal
    currency: str
    created_at: UtcDatetime


# ---------- Summary of a month ----------


class SummaryOut(BaseModel):
    saved: Decimal
    spent: Decimal
    budget: Decimal
    currency: str
    # False when prices could not be reached: `saved` is then 0.00, not a real result.
    prices_available: bool
    # What the month will have cost at the pace of the days gone by: for the current
    # month, spent / days so far * days in the month; for a past month, what was spent.
    forecast: Decimal
    # True when there is a budget and the forecast goes over it.
    over_budget_forecast: bool
