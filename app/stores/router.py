"""Routes of the stores module, all under /api/stores."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import current_user_id
from app.stores import schemas, service
from app.stores.connector import LivePricesUnavailable

router = APIRouter(prefix="/api/stores", tags=["stores"])

NOT_FOUND = "Store not found"
NAME_TAKEN = "A store with this name already exists"
HAS_PRICES = "This store still has prices, so it cannot be deleted"

# Reading stores and comparing a basket is public. Adding, changing or deleting a store, and
# bringing in its prices, needs a signed in user (any user, 401 without a token), like in the
# prices module: without it anyone on the internet could rename a store or add fake prices.


@router.post("", response_model=schemas.StoreOut, status_code=201)
def create_store(
    data: schemas.StoreCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # Two stores cannot have the same name.
    if service.get_store_by_name(db, data.name) is not None:
        raise HTTPException(status_code=409, detail=NAME_TAKEN)
    return service.create_store(db, data)


@router.get("", response_model=list[schemas.StoreOut])
def list_stores(db: Session = Depends(get_db)):
    return service.list_stores(db)


@router.get("/competitiveness", response_model=list[schemas.StoreCompetitiveness])
def competitiveness(db: Session = Depends(get_db)):
    # This route must come before "/{store_id}", or FastAPI would try to read
    # the word "competitiveness" as a store id.
    return service.competitiveness(db)


@router.post("/basket-cost", response_model=list[schemas.StoreBasketCost])
def basket_cost(data: schemas.BasketIn, db: Session = Depends(get_db)):
    # POST because the client sends a whole basket (a list of products) in the body.
    # Like "/competitiveness", it comes before "/{store_id}".
    # A product that does not exist gives 404, instead of being "missing" in every store.
    unknown = service.unknown_products(db, data.items)
    if unknown:
        raise HTTPException(status_code=404, detail=f"Product not found: {unknown}")
    return service.basket_cost(db, data.items)


@router.get("/{store_id}", response_model=schemas.StoreOut)
def read_store(store_id: int, db: Session = Depends(get_db)):
    store = service.get_store(db, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return store


@router.patch("/{store_id}", response_model=schemas.StoreOut)
def update_store(
    store_id: int,
    data: schemas.StoreUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    store = service.get_store(db, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    # The new name cannot belong to another store.
    if data.name is not None:
        same_name = service.get_store_by_name(db, data.name)
        if same_name is not None and same_name.id != store_id:
            raise HTTPException(status_code=409, detail=NAME_TAKEN)
    return service.update_store(db, store, data)


@router.delete("/{store_id}", status_code=204)
def delete_store(store_id: int, me: int = Depends(current_user_id), db: Session = Depends(get_db)):
    store = service.get_store(db, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    # A store with prices is not deleted, so no price points to a store that is gone.
    if service.has_prices(db, store):
        raise HTTPException(status_code=409, detail=HAS_PRICES)
    service.delete_store(db, store)


@router.post("/{store_id}/fetch-prices", response_model=schemas.FetchPricesOut)
def fetch_prices(
    store_id: int,
    source: Literal["sample", "ebay"] = "sample",
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    # Reads the store's prices with the connector and saves them in prices.
    # ?source=ebay asks the real eBay API instead of the sample file.
    store = service.get_store(db, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    # eBay prices can only be saved in the eBay store, never in another store.
    if source == "ebay" and "ebay." not in store.website:
        raise HTTPException(status_code=400, detail="eBay prices are only for the eBay store")
    try:
        return service.fetch_prices(db, store, source)
    except LivePricesUnavailable as error:
        raise HTTPException(status_code=503, detail=f"Live prices not available: {error}")
