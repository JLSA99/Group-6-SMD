"""Table of the prices module: price_offers.

Money is always NUMERIC (Decimal in Python), never a float.
Every new reading of a product in a store is a new row (price history).
"""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String

from app.database import Base, utc_now


class PriceOffer(Base):
    __tablename__ = "price_offers"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    price = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False, default="EUR")
    url = Column(String(500))
    observed_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
