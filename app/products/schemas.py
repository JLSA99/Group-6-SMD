"""Shapes of the data the products API receives and returns (Pydantic).

"Create" class: what the client sends in a POST.
"Update" class: what the client sends in a PATCH (only the fields that change).
"Out" class: what the API returns.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Text without spaces at the start and end; it cannot be empty.
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

# Where a search or a store listing matched the catalogue.
# "catalogue" means there was no search text, so nothing was ranked.
MatchedOn = Literal["ean", "name", "brand", "category", "catalogue"]


class ProductCreate(BaseModel):
    name: RequiredText = Field(max_length=255)
    brand: str | None = Field(default=None, max_length=100)
    ean: str | None = Field(default=None, max_length=14)
    category: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)


class ProductUpdate(BaseModel):
    """PATCH: only the fields sent are changed."""

    name: RequiredText | None = Field(default=None, max_length=255)
    brand: str | None = Field(default=None, max_length=100)
    ean: str | None = Field(default=None, max_length=14)
    category: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    brand: str | None
    ean: str | None
    category: str | None
    image_url: str | None


class ProductMatchIn(BaseModel):
    """A listing as a store writes it: its title, and the barcode if it has one."""

    name: RequiredText = Field(max_length=255)
    brand: str | None = Field(default=None, max_length=100)
    # A store may put spaces in the barcode. We compare the digits only.
    ean: str | None = Field(default=None, max_length=32)


class ProductSearchHit(BaseModel):
    """One catalogue product, plus how well it matched (the calculated result)."""

    product: ProductOut
    # 0 to 100. Higher is a closer match. 0 means "not ranked".
    score: int
    matched_on: MatchedOn
