"""Routes of the products module, all under /api/products."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.products import schemas, service

router = APIRouter(prefix="/api/products", tags=["products"])


@router.post("", response_model=schemas.ProductOut, status_code=201)
def create_product(data: schemas.ProductCreate, db: Session = Depends(get_db)):
    # Two products cannot have the same EAN.
    try:
        return service.create_product(db, data)
    except service.DuplicateEan as error:
        raise HTTPException(
            status_code=409, detail="A product with this EAN already exists"
        ) from error


@router.get("", response_model=list[schemas.ProductOut])
def list_products(db: Session = Depends(get_db)):
    return service.list_products(db)


@router.get("/{product_id:int}", response_model=schemas.ProductOut)
def read_product(product_id: int, db: Session = Depends(get_db)):
    # Other modules (for example users, for its price alerts) use this to check that a
    # product exists: 200 with the product, or 404 if it does not.
    product = service.get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product
