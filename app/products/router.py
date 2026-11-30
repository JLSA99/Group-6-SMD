from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.products.schemas import ProductCreate, ProductOut
from app.products.service import create_product, list_products

router = APIRouter()


@router.post("/", response_model=ProductOut, status_code=201)
def create(product: ProductCreate, db: Session = Depends(get_db)):
    return create_product(db, product)


@router.get("/", response_model=list[ProductOut])
def list_all(db: Session = Depends(get_db)):
    return list_products(db)