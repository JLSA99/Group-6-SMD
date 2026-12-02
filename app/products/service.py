"""Logic of the products module (no HTTP here; the router handles that)."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.products import models, schemas


class DuplicateEan(Exception):
    """Another product already has this EAN."""


def create_product(db: Session, data: schemas.ProductCreate):
    new_product = models.Product(
        name=data.name,
        brand=data.brand,
        # An empty EAN means "no EAN": store NULL, because the EAN is unique.
        ean=data.ean or None,
        category=data.category,
        image_url=data.image_url,
    )
    db.add(new_product)
    try:
        db.commit()
    except IntegrityError as error:
        # The database refused a repeated EAN (also if two requests arrive together).
        db.rollback()
        raise DuplicateEan from error
    db.refresh(new_product)
    return new_product


def list_products(db: Session):
    return db.query(models.Product).order_by(models.Product.id).all()


def get_product(db: Session, product_id: int):
    """One product, or None if there is no product with this id."""
    return db.get(models.Product, product_id)
