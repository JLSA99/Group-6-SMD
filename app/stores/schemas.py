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

# The rule for a website: "http://" or "https://", then an address with a dot and no spaces.
WEBSITE = r"^https?://[^\s/]+\.[^\s]+$"


# Step 2: The form to add a new store.
# Each line is one value and its rules. If a rule is broken, the API refuses the data.
# - name: between 1 and 100 characters. Spaces at the start and the end are removed first
#   (str_strip_whitespace), so a name made only of spaces is refused.
# - website: up to 500 characters. It must start with "http://" or "https://" and then
#   have a real address with a dot, like "www.fnac.es", so "https://" alone is refused.
# - country: two capital letters, like "ES". If we don't give one, it is "ES".
# - shipping_cost: 0 or more, with at most 2 decimals. If we don't give one, it is 0.00.
# - free_shipping_threshold: same rules as the price, but it can be left empty
#   (empty means the store never gives free delivery).
class StoreCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    website: str = Field(max_length=500, pattern=WEBSITE)
    country: str = Field(default="ES", pattern=r"^[A-Z]{2}$")
    shipping_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    free_shipping_threshold: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


# Step 3: The form to change a store.
# The rules are the same as in Step 2, but every value can be left out,
# so people only send the values they want to change.
class StoreUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    website: str | None = Field(default=None, max_length=500, pattern=WEBSITE)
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


# Step 6: One line of the basket: which product and how many.
# quantity must be at least 1. If we don't give one, it is 1.
class BasketItem(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=1000)


# Step 7: The basket the client sends: a list with at least one line.
class BasketIn(BaseModel):
    items: list[BasketItem] = Field(min_length=1)


# Step 8: What the API gives back for each store: how much the whole basket costs there.
# - has_all_products: True if the store sells every product of the basket.
# - missing_product_ids: the products the store does not sell (empty if it has them all).
# - subtotal: the products only. shipping: the delivery price (0.00 if it is free).
# - total: subtotal plus shipping, only if the store sells every product. If something is
#   missing it is None (null), so a half basket never looks like the cheapest one.
class StoreBasketCost(BaseModel):
    store_id: int
    name: str
    has_all_products: bool
    missing_product_ids: list[int]
    subtotal: Decimal
    shipping: Decimal
    total: Decimal | None
