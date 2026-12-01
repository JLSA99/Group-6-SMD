"""Tables of the baskets module: shopping_lists and shopping_list_items.

A user makes shopping lists, and each list has items: a product and how many.
Timestamps are stored in UTC.
"""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base, utc_now


class ShoppingList(Base):
    __tablename__ = "shopping_lists"

    id = Column(Integer, primary_key=True)
    # Plain id, no ForeignKey: users is another module, and modules talk to each
    # other through the API, not the database.
    user_id = Column(Integer, nullable=False)
    name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    # The items of the list. Deleting a list deletes its items too.
    items = relationship(
        "ShoppingListItem", back_populates="shopping_list", cascade="all, delete-orphan"
    )


class ShoppingListItem(Base):
    __tablename__ = "shopping_list_items"

    id = Column(Integer, primary_key=True)
    # Both tables belong to this module, so this one is a real ForeignKey.
    shopping_list_id = Column(Integer, ForeignKey("shopping_lists.id"), nullable=False)
    # Plain id: the product belongs to the products module.
    product_id = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    shopping_list = relationship("ShoppingList", back_populates="items")
