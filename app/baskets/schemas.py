"""Shapes of the data the baskets API receives and returns (Pydantic).

"Create" classes: what the client sends in a POST.
"Out" classes: what the API returns.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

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
    user_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    # A list can be created with its items in the same request, or empty.
    items: list[ShoppingListItemCreate] = []


class ShoppingListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    created_at: datetime
    items: list[ShoppingListItemOut]
