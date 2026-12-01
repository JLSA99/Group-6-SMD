"""Table of the prices module: price_offers.

Money is always NUMERIC (Decimal in Python), never a float.
Every new reading of a product in a store is a new row (price history).
"""

from sqlalchemy import Column, DateTime, Integer, String

from app.database import Base, Money, utc_now


class PriceOffer(Base):
    __tablename__ = "price_offers"

    id = Column(Integer, primary_key=True)
    # Plain ids, no ForeignKey: products and stores are other modules,
    # and modules talk to each other through the API, not the database.
    product_id = Column(Integer, nullable=False)
    store_id = Column(Integer, nullable=False)
    price = Column(Money, nullable=False)  # shared type: Decimal, 2 decimals, never a float
    currency = Column(String(3), nullable=False, default="EUR")
    url = Column(String(500))
    observed_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
