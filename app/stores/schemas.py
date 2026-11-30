"""Shapes of the data the stores API receives and returns (Pydantic)."""

from pydantic import BaseModel, ConfigDict, Field


class StoreCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    website: str | None = None


class StoreOut(StoreCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
