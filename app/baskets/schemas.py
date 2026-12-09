"""Shapes of the data the baskets API receives and returns (Pydantic).

"Create" classes: what the client sends in a POST.
"Update" classes: what the client sends in a PATCH (only the fields to change).
"Out" classes: what the API returns.
Money is Decimal, so it is returned as a string ("462.99").
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def as_utc(value):
    """Return the timestamp in UTC, so JSON always ends in "Z".

    SQLite loses the time zone (we store UTC); PostgreSQL keeps it.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]

# ---------- Items ----------


class ShoppingListItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, gt=0, le=1000)


class ShoppingListItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: int


# ---------- Shopping lists ----------


class ShoppingListCreate(BaseModel):
    # Spaces around the name are removed, so a name of only spaces is refused (422).
    model_config = ConfigDict(str_strip_whitespace=True)

    user_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    # A list can be created with its items in the same request, or empty.
    items: list[ShoppingListItemCreate] = []


class ShoppingListUpdate(BaseModel):
    """PATCH: send only what changes. `items`, when sent, replaces all the items."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    items: list[ShoppingListItemCreate] | None = None


class ShoppingListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    created_at: UtcDatetime
    items: list[ShoppingListItemOut]


# ---------- Cheapest basket (calculated) ----------


class OneStoreOption(BaseModel):
    """Buy the whole list in one store."""

    store_id: int
    store_name: str
    subtotal: Decimal
    shipping: Decimal
    total: Decimal


class SplitStorePart(BaseModel):
    """The part of the list bought in one store when the list is split."""

    store_id: int
    store_name: str
    product_ids: list[int]
    subtotal: Decimal
    shipping: Decimal


class SplitOption(BaseModel):
    """Buy each product where it is cheapest, paying shipping in every store used."""

    stores: list[SplitStorePart]
    subtotal: Decimal
    shipping: Decimal
    total: Decimal


class CheapestBasketOut(BaseModel):
    list_id: int
    name: str
    # Products of the list that no store sells: left out of both options.
    unavailable_product_ids: list[int]
    one_store: OneStoreOption | None
    split: SplitOption | None
    # Which option is cheaper ("one_store" wins a tie: one delivery is simpler).
    best: Literal["one_store", "split"] | None
    # How much the best option saves compared to the other one (0.00 if only one exists).
    savings: Decimal
