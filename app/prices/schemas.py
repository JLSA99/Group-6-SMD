"""Shapes of the data the prices API receives and returns (Pydantic)."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PriceOfferCreate(BaseModel):
    product_id: int
    store_id: int
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    url: str | None = None


class PriceOfferOut(PriceOfferCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    observed_at: datetime
