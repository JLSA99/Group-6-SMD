"""Shapes of the data the products API receives and returns (Pydantic).

"Create" class: what the client sends in a POST.
"Update" class: what the client sends in a PATCH (only the fields that change).
"Out" class: what the API returns.
"""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

# Text without spaces at the start and end; it cannot be empty.
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

# Where a search or a store listing matched the catalogue.
# "catalogue" means there was no search text, so nothing was ranked.
MatchedOn = Literal["ean", "name", "brand", "category", "catalogue"]

# An image is only loaded over https, so "http://", "javascript:" or plain text is refused.
# "https://" must be followed by an address with a dot and no spaces (same idea as the
# stores website rule). Empty or missing means "no image".
IMAGE_URL = re.compile(r"^https://[^\s/]+\.[^\s]+$")
IMAGE_URL_ERROR = "image_url must be an https:// URL"


class ProductCreate(BaseModel):
    name: RequiredText = Field(max_length=255)
    brand: str | None = Field(default=None, max_length=100)
    ean: str | None = Field(default=None, max_length=14)
    category: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("image_url")
    @classmethod
    def image_url_is_https(cls, value: str | None) -> str | None:
        return check_image_url(value)


def check_image_url(value: str | None) -> str | None:
    """The image URL, or a validation error (422) if it is not empty and not https."""
    if value is None:
        return None
    value = value.strip()
    if value and not IMAGE_URL.match(value):
        raise ValueError(IMAGE_URL_ERROR)
    return value


class ProductUpdate(BaseModel):
    """PATCH: only the fields sent are changed."""

    name: RequiredText | None = Field(default=None, max_length=255)
    brand: str | None = Field(default=None, max_length=100)
    ean: str | None = Field(default=None, max_length=14)
    category: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("image_url")
    @classmethod
    def image_url_is_https(cls, value: str | None) -> str | None:
        return check_image_url(value)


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
