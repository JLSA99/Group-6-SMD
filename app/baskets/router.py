"""Routes of the baskets module, all under /api/baskets.

Reading, changing or deleting one list needs the user_id, and only finds that user's lists.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.baskets import clients, schemas, service
from app.database import get_db

router = APIRouter(prefix="/api/baskets", tags=["baskets"])

NOT_FOUND = "Shopping list not found"


@router.post("", response_model=schemas.ShoppingListOut, status_code=201)
def create_list(data: schemas.ShoppingListCreate, db: Session = Depends(get_db)):
    # The user and the products are plain ids of other modules: they are not checked.
    return service.create_list(db, data)


@router.get("", response_model=list[schemas.ShoppingListOut])
def list_lists(user_id: int | None = None, db: Session = Depends(get_db)):
    # Optional filter: /api/baskets?user_id=1
    return service.list_lists(db, user_id)


# ---------- One list ----------
# Only numbers ({list_id:int}), so a word after /api/baskets/ is never read as a list id.


def list_or_404(db, user_id, list_id):
    shopping_list = service.get_list(db, user_id, list_id)
    if shopping_list is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return shopping_list


@router.get("/{list_id:int}", response_model=schemas.ShoppingListOut)
def read_list(list_id: int, user_id: int, db: Session = Depends(get_db)):
    return list_or_404(db, user_id, list_id)


@router.patch("/{list_id:int}", response_model=schemas.ShoppingListOut)
def update_list(
    list_id: int, user_id: int, data: schemas.ShoppingListUpdate, db: Session = Depends(get_db)
):
    return service.update_list(db, list_or_404(db, user_id, list_id), data)


@router.delete("/{list_id:int}", status_code=204)
def delete_list(list_id: int, user_id: int, db: Session = Depends(get_db)):
    service.delete_list(db, list_or_404(db, user_id, list_id))


# ---------- Cheapest basket (asks prices and stores) ----------


def get_prices_lookup():
    """How baskets gets the latest prices of a product. Tests replace it with fake prices."""
    return clients.get_latest_prices


def get_stores_lookup():
    """How baskets gets the stores and their shipping. Tests replace it with fake stores."""
    return clients.get_stores


@router.get("/{list_id:int}/cheapest", response_model=schemas.CheapestBasketOut)
def cheapest_basket(
    list_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    get_latest_prices=Depends(get_prices_lookup),
    get_stores=Depends(get_stores_lookup),
):
    # /api/baskets/1/cheapest?user_id=1 -> one store vs. split across stores, with shipping
    shopping_list = list_or_404(db, user_id, list_id)
    try:
        return service.cheapest_basket_of_list(shopping_list, get_latest_prices, get_stores)
    except clients.DataUnavailable as error:
        raise HTTPException(
            status_code=503, detail="Prices or stores are not available right now"
        ) from error
