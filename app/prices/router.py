"""Routes of the prices module, all under /api/prices."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.prices import models, schemas

router = APIRouter(prefix="/api/prices", tags=["prices"])


@router.post("/offers", response_model=schemas.PriceOfferOut, status_code=201)
def create_offer(offer: schemas.PriceOfferCreate, db: Session = Depends(get_db)):
    # TODO: once the products and stores modules are merged, check through
    # their API that the product and the store exist (404 if not).
    new_offer = models.PriceOffer(
        product_id=offer.product_id,
        store_id=offer.store_id,
        price=offer.price,
        currency=offer.currency.upper(),
        url=offer.url,
    )
    db.add(new_offer)
    db.commit()
    db.refresh(new_offer)
    return new_offer


@router.get("/offers", response_model=list[schemas.PriceOfferOut])
def list_offers(product_id: int | None = None, db: Session = Depends(get_db)):
    # Optional filter: /api/prices/offers?product_id=1
    query = db.query(models.PriceOffer)
    if product_id is not None:
        query = query.filter(models.PriceOffer.product_id == product_id)
    return query.all()
