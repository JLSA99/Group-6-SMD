"""Table of the products module: products."""

from sqlalchemy import Column, Integer, String

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    brand = Column(String(100))
    image_url = Column(String(500))
