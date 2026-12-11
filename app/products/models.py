"""Table of the products module: products.

The EAN (barcode) is unique, so the same product is not saved twice.
"""

from sqlalchemy import Column, Index, Integer, String, text

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    brand = Column(String(100))
    # Optional, but two products cannot share an EAN. The uniqueness is a filtered index (see
    # __table_args__), because Azure SQL treats NULL as a value in a plain UNIQUE constraint
    # and would accept only one product without EAN.
    ean = Column(String(14))
    category = Column(String(100))
    image_url = Column(String(500))

    __table_args__ = (
        Index(
            "ix_products_ean_unique",
            "ean",
            unique=True,
            sqlite_where=text("ean IS NOT NULL"),
            postgresql_where=text("ean IS NOT NULL"),
            mssql_where=text("ean IS NOT NULL"),
        ),
    )
