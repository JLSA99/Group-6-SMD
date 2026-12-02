"""Tables of the users module: users and price_alerts.

Money is always NUMERIC (Decimal in Python), never a float.
Timestamps are stored in UTC.
"""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String

from app.database import Base, Money, utc_now


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), nullable=False, unique=True)
    name = Column(String(100), nullable=False)
    # We never store the password itself, only a salted hash of it.
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class PriceAlert(Base):
    __tablename__ = "price_alerts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    # The product belongs to the products module. Modules talk through the API,
    # not through each other's tables, so this is a plain id (no foreign key).
    product_id = Column(Integer, nullable=False)
    target_price = Column(Money, nullable=False)  # shared type: Decimal, 2 decimals, never a float
    currency = Column(String(3), nullable=False, default="EUR")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
