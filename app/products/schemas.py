"""Shapes of the data the products API receives and returns (Pydantic).

"Create" class: what the client sends in a POST.
"Out" class: what the API returns.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Text without spaces at the start and end; it cannot be empty.
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ProductCreate(BaseModel):
    name: RequiredText = Field(max_length=255)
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
