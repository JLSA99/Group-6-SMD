"""Routes of the products module, all under /api/products."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.products import schemas, service
from app.security import current_user_id

router = APIRouter(prefix="/api/products", tags=["products"])

NOT_FOUND = "Product not found"
EAN_TAKEN = "A product with this EAN already exists"

# Reading the catalogue, searching and matching are public. Adding, changing or deleting a
# product needs a signed-in user (any user, 401 without a token): the catalogue is shared,
# so anyone on the internet could otherwise change it for everyone.


def _product_or_404(db, product_id):
    product = service.get_product(db, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return product


@router.post("", response_model=schemas.ProductOut, status_code=201)
def create_product(
    data: schemas.ProductCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # Two products cannot have the same EAN.
    try:
        return service.create_product(db, data)
    except service.DuplicateEan as error:
        raise HTTPException(status_code=409, detail=EAN_TAKEN) from error


@router.get("", response_model=list[schemas.ProductOut])
def list_products(db: Session = Depends(get_db)):
    return service.list_products(db)


# /search and /match are words, so they are registered before /{product_id}.
# The id route only accepts a number, so those words are not read as an id.


@router.get("/search", response_model=list[schemas.ProductSearchHit])
def search_products(q: str = "", db: Session = Depends(get_db)):
    # /api/products/search?q=iphone -> best matches first, with a score.
    # No q: the whole catalogue, A to Z, score 0.
    return service.search_products(db, q)


@router.post("/match", response_model=schemas.ProductSearchHit)
def match_product(data: schemas.ProductMatchIn, db: Session = Depends(get_db)):
    # One store listing -> the single catalogue product it is, or 404.
    found = service.match_product(db, data)
    if found is None:
        raise HTTPException(status_code=404, detail="No matching product")
    return found


@router.get("/{product_id:int}", response_model=schemas.ProductOut)
def read_product(product_id: int, db: Session = Depends(get_db)):
    # Other modules (for example users, for its price alerts) use this to check that a
    # product exists: 200 with the product, or 404 if it does not.
    return _product_or_404(db, product_id)


@router.patch("/{product_id:int}", response_model=schemas.ProductOut)
def update_product(
    product_id: int,
    data: schemas.ProductUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # Only the fields in the body change. An unknown id is 404.
    product = _product_or_404(db, product_id)
    try:
        return service.update_product(db, product, data)
    except service.DuplicateEan as error:
        raise HTTPException(status_code=409, detail=EAN_TAKEN) from error


@router.delete("/{product_id:int}", status_code=204)
def delete_product(
    product_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    service.delete_product(db, _product_or_404(db, product_id))
