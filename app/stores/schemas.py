"""Shapes of the data the stores API receives and returns (Pydantic).

"Create": what the client sends to add a store.
"Update": what the client sends to change a store (only the fields that change).
"Out": what the API gives back. Money is returned as a string in JSON ("7.20").
"""

# Step 1: Import the tools we need.
# Decimal stores exact numbers like 7.20.
# Pydantic checks the data people send to our API before we use it:
# BaseModel is the starting point for each form, and Field lets us add rules to each value.
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# Step 2: The form to add a new store.
# Each line is one value and its rules. If a rule is broken, the API refuses the data.
# - name: between 1 and 100 characters.
# - website: up to 500 characters, and it must start with "http://" or "https://".
# - country: two capital letters, like "ES". If we don't give one, it is "ES".
# - shipping_cost: 0 or more, with at most 2 decimals. If we don't give one, it is 0.00.
# - free_shipping_threshold: same rules as the price, but it can be left empty
#   (empty means the store never gives free delivery).
class StoreCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    website: str = Field(max_length=500, pattern=r"^https?://")
    country: str = Field(default="ES", pattern=r"^[A-Z]{2}$")
    shipping_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    free_shipping_threshold: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


# Step 3: The form to change a store.
# The rules are the same as in Step 2, but every value can be left out,
# so people only send the values they want to change.
class StoreUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    website: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    shipping_cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    free_shipping_threshold: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


# Step 4: What the API gives back about a store.
# It's the same values as the form, plus id, the store's number.
# from_attributes=True lets us build this straight from a Store saved in the database.
class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    website: str
    country: str
    shipping_cost: Decimal
    free_shipping_threshold: Decimal | None


class StoreCompetitiveness(BaseModel):
    """How often a store has the best price, out of the products it sells."""

    store_id: int
    name: str
    products_compared: int
    best_price_count: int
    # Percentage with one decimal, for example "66.7".
    share_percent: Decimal


# Step 5: What the API gives back after bringing in a store's prices:
# how many prices were saved, and the barcodes of products we don't know yet.
class FetchPricesOut(BaseModel):
    store_id: int
    prices_saved: int
    skipped_eans: list[str]
