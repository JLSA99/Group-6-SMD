"""Routes of the prices module, all under /api/prices."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.prices import clients, schemas, service

router = APIRouter(prefix="/api/prices", tags=["prices"])

NO_PRICES = "This product has no prices yet"
NO_OFFER = "Price offer not found"


def exists_lookups():
    """How prices asks products and stores if an item exists. Tests replace it with fakes."""
    return {"product": clients.product_exists, "store": clients.store_exists}


@router.post("/offers", response_model=schemas.PriceOfferOut, status_code=201)
def create_offer(
    offer: schemas.PriceOfferCreate,
    db: Session = Depends(get_db),
    exists=Depends(exists_lookups),
):
    # A price needs an existing product and an existing store. Only their own modules
    # can tell, so prices asks them through their API (404 if not, 503 if they do not answer).
    try:
        product_found = exists["product"](offer.product_id)
        store_found = exists["store"](offer.store_id)
    except clients.LookupUnavailable as error:
        raise HTTPException(
            status_code=503, detail="Products or stores are not available right now"
        ) from error
    if not product_found:
        raise HTTPException(status_code=404, detail="Product not found")
    if not store_found:
        raise HTTPException(status_code=404, detail="Store not found")
    return service.create_offer(db, offer)


@router.get("/offers", response_model=list[schemas.PriceOfferOut])
def list_offers(
    product_id: int | None = None,
    store_id: int | None = None,
    db: Session = Depends(get_db),
):
    # Optional filters: /api/prices/offers?product_id=1&store_id=2
    # Oldest first, so the list is the price history.
    return service.list_offers(db, product_id, store_id)


@router.get("/offers/lowest", response_model=schemas.PriceOfferOut)
def lowest_offer(product_id: int, db: Session = Depends(get_db)):
    # /api/prices/offers/lowest?product_id=1 -> the cheapest current offer
    offer = service.lowest_offer(db, product_id)
    if offer is None:
        raise HTTPException(status_code=404, detail=NO_PRICES)
    return offer


@router.get("/offers/stats", response_model=schemas.PriceStats)
def price_stats(
    product_id: int,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    # /api/prices/offers/stats?product_id=1 -> lowest now and the last 30 days
    stats = service.price_stats(db, product_id, days)
    if stats is None:
        raise HTTPException(status_code=404, detail=NO_PRICES)
    return stats


# ---------- One offer: read, correct, delete ----------
# ":int" so that "lowest" and "stats" above are never read as an offer id.


def offer_or_404(db, offer_id):
    offer = service.get_offer(db, offer_id)
    if offer is None:
        raise HTTPException(status_code=404, detail=NO_OFFER)
    return offer


@router.get("/offers/{offer_id:int}", response_model=schemas.PriceOfferOut)
def read_offer(offer_id: int, db: Session = Depends(get_db)):
    return offer_or_404(db, offer_id)


@router.patch("/offers/{offer_id:int}", response_model=schemas.PriceOfferOut)
def update_offer(offer_id: int, data: schemas.PriceOfferUpdate, db: Session = Depends(get_db)):
    # For example {"price": "1.79"} to correct a price that was read wrong.
    return service.update_offer(db, offer_or_404(db, offer_id), data)


@router.delete("/offers/{offer_id:int}", status_code=204)
def delete_offer(offer_id: int, db: Session = Depends(get_db)):
    service.delete_offer(db, offer_or_404(db, offer_id))
