"""Routes of the baskets module, all under /api/baskets.

Reading, changing or deleting one list needs the user_id, and only finds that user's lists.
Every route also needs the login token (app/security.py): 401 without it, 403 when the
user_id is not the signed-in user's.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.baskets import clients, schemas, service
from app.database import get_db
from app.security import check_user, current_user_id

router = APIRouter(prefix="/api/baskets", tags=["baskets"])

NOT_FOUND = "Shopping list not found"


@router.post("", response_model=schemas.ShoppingListOut, status_code=201)
def create_list(
    data: schemas.ShoppingListCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, data.user_id)
    # The products are plain ids of another module: they are not checked.
    return service.create_list(db, data)


@router.get("", response_model=list[schemas.ShoppingListOut])
def list_lists(user_id: int, me: int = Depends(current_user_id), db: Session = Depends(get_db)):
    check_user(me, user_id)
    # /api/baskets?user_id=1 -> my lists (only my own: nobody can list everyone's lists)
    return service.list_lists(db, user_id)


@router.delete("", status_code=204)
def delete_my_lists(
    user_id: int, me: int = Depends(current_user_id), db: Session = Depends(get_db)
):
    check_user(me, user_id)
    # DELETE /api/baskets?user_id=1 -> deletes all my lists and their items (account deletion).
    # 204 even if there were none, so it can safely be called more than once.
    service.delete_all_lists(db, user_id)


# ---------- One list ----------
# Only numbers ({list_id:int}), so a word after /api/baskets/ is never read as a list id.


def list_or_404(db, user_id, list_id):
    shopping_list = service.get_list(db, user_id, list_id)
    if shopping_list is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return shopping_list


@router.get("/{list_id:int}", response_model=schemas.ShoppingListOut)
def read_list(
    list_id: int,
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    return list_or_404(db, user_id, list_id)


@router.patch("/{list_id:int}", response_model=schemas.ShoppingListOut)
def update_list(
    list_id: int,
    user_id: int,
    data: schemas.ShoppingListUpdate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    return service.update_list(db, list_or_404(db, user_id, list_id), data)


@router.post("/{list_id:int}/items", response_model=schemas.ShoppingListOut)
def add_item(
    list_id: int,
    user_id: int,
    item: schemas.ShoppingListItemCreate,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
    # POST /api/baskets/1/items?user_id=1 {"product_id": 10, "quantity": 2} adds one product
    # (or adds up its quantity) without sending the whole list, so quick adds never drop one.
    return service.add_item(db, list_or_404(db, user_id, list_id), item.product_id, item.quantity)


@router.delete("/{list_id:int}", status_code=204)
def delete_list(
    list_id: int,
    user_id: int,
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    check_user(me, user_id)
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
    me: int = Depends(current_user_id),
    db: Session = Depends(get_db),
    get_latest_prices=Depends(get_prices_lookup),
    get_stores=Depends(get_stores_lookup),
):
    check_user(me, user_id)
    # /api/baskets/1/cheapest?user_id=1 -> one store vs. split across stores, with shipping
    shopping_list = list_or_404(db, user_id, list_id)
    try:
        return service.cheapest_basket_of_list(shopping_list, get_latest_prices, get_stores)
    except clients.DataUnavailable as error:
        raise HTTPException(
            status_code=503, detail="Prices or stores are not available right now"
        ) from error
