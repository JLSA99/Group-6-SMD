"""Routes of the baskets module, all under /api/baskets."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.baskets import schemas, service
from app.database import get_db

router = APIRouter(prefix="/api/baskets", tags=["baskets"])


@router.post("", response_model=schemas.ShoppingListOut, status_code=201)
def create_list(data: schemas.ShoppingListCreate, db: Session = Depends(get_db)):
    # TODO (M3): check through the users API that the user exists (404 if not),
    # and through the products API that each product exists.
    return service.create_list(db, data)


@router.get("", response_model=list[schemas.ShoppingListOut])
def list_lists(user_id: int | None = None, db: Session = Depends(get_db)):
    # Optional filter: /api/baskets?user_id=1
    return service.list_lists(db, user_id)
