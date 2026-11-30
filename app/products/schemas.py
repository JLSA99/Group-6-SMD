"""Shapes of the data the products API receives and returns (Pydantic)."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

# ---------- Products ----------


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: str | None = None
    image_url: str | None = None


class ProductOut(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---------- Search (combines products, stores and prices) ----------


class StoreOffer(BaseModel):
    store: str
    price: Decimal
    currency: str
    url: str | None = None


class SearchResult(BaseModel):
    product_id: int
    name: str
    image_url: str | None = None
    offers: list[StoreOffer]
    best_offer: StoreOffer | None = None
