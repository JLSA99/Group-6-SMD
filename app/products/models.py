"""Table of the products module: products.

The EAN (barcode) is unique, so the same product is not saved twice.
"""

from sqlalchemy import Column, Integer, String

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    brand = Column(String(100))
    # Optional, but two products cannot share an EAN (several NULLs are allowed).
    ean = Column(String(14), unique=True)
    category = Column(String(100))
    image_url = Column(String(500))
