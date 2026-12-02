"""Table of the stores module: stores.

Sara F. (issue #10). A store is an online shop where we read prices.
Money columns use the shared Money type, so they are never floats.
"""

# Step 1: Import the tools we need.
# Decimal stores exact numbers like 0.00. Column, Integer and String describe the columns.
# Base, Money and TimestampMixin come from app/database.py, our shared database setup.
from decimal import Decimal

from sqlalchemy import Column, Integer, String

from app.database import Base, Money, TimestampMixin


# Step 2: Create the stores table.
# Store is built from Base, like every table, and from TimestampMixin,
# so each store also gets the date it was created and the date it was last changed.
class Store(TimestampMixin, Base):
    __tablename__ = "stores"

    # Step 3: Give each store a number to find it by.
    # The database picks the number by itself: 1, 2, 3...
    id = Column(Integer, primary_key=True)

    # Step 4: Describe the store.
    # Each store has a name, a website and a country. None of them can be left empty.
    # Two stores cannot have the same name, so the list is never confusing.
    name = Column(String(100), nullable=False, unique=True)
    website = Column(String(500), nullable=False)
    # Country code with two letters, for example "ES". If we don't give one, it is "ES".
    country = Column(String(2), nullable=False, default="ES")

    # Step 5: Save the delivery prices, using Money so prices are always exact.
    # What the store charges to deliver one order. If we don't give one, it is 0.00.
    shipping_cost = Column(Money, nullable=False, default=Decimal("0.00"))
    # If the basket costs at least this much, shipping is free.
    # Empty means the store never gives free shipping.
    free_shipping_threshold = Column(Money, nullable=True)
