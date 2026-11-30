"""Routes of the products module, all under /api/products."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.prices.models import PriceOffer
from app.products import models, schemas
from app.stores.models import Store

router = APIRouter(prefix="/api/products", tags=["products"])


@router.post("", response_model=schemas.ProductOut, status_code=201)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    new_product = models.Product(
        name=product.name,
        brand=product.brand,
        image_url=product.image_url,
    )
    db.add(new_product)
    db.commit()
    db.refresh(new_product)
    return new_product


@router.get("", response_model=list[schemas.ProductOut])
def list_products(db: Session = Depends(get_db)):
    return db.query(models.Product).all()


@router.get("/search", response_model=list[schemas.SearchResult])
def search(q: str, db: Session = Depends(get_db)):
    """Best-deal search: GET /api/products/search?q=iphone

    For every product whose name contains the text, it returns the stores that
    sell it, the price in each one, and the cheapest offer.
    TODO (owner): read prices and stores through their API, not their tables.
    """
    products = db.query(models.Product).filter(models.Product.name.ilike(f"%{q}%")).all()

    results = []
    for product in products:
        offers_in_db = db.query(PriceOffer).filter(PriceOffer.product_id == product.id).all()

        offers = []
        for offer_in_db in offers_in_db:
            store = db.get(Store, offer_in_db.store_id)
            offer = schemas.StoreOffer(
                store=store.name,
                price=offer_in_db.price,
                currency=offer_in_db.currency,
                url=offer_in_db.url,
            )
            offers.append(offer)

        # The best offer is the one with the lowest price.
        best_offer = None
        for offer in offers:
            if best_offer is None or offer.price < best_offer.price:
                best_offer = offer

        result = schemas.SearchResult(
            product_id=product.id,
            name=product.name,
            image_url=product.image_url,
            offers=offers,
            best_offer=best_offer,
        )
        results.append(result)

    return results
