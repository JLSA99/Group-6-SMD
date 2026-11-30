from sqlalchemy.orm import Session

from app.products.models import Product
from app.products.schemas import ProductCreate


def create_product(db: Session, product: ProductCreate) -> Product:
    db_product = Product(**product.model_dump())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product


def list_products(db: Session) -> list[Product]:
    return db.query(Product).all()