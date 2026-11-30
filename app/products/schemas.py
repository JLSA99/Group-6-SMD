from pydantic import BaseModel


class ProductCreate(BaseModel):
    name: str
    brand: str | None = None
    ean: str | None = None
    category: str | None = None
    image_url: str | None = None


class ProductOut(BaseModel):
    id: int
    name: str
    brand: str | None = None
    ean: str | None = None
    category: str | None = None
    image_url: str | None = None

    class Config:
        from_attributes = True