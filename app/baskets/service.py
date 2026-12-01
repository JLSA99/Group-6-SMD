"""Logic of the baskets module (no HTTP here; the router handles that)."""

from sqlalchemy.orm import Session

from app.baskets import models, schemas


def create_list(db: Session, data: schemas.ShoppingListCreate):
    new_list = models.ShoppingList(
        user_id=data.user_id,
        name=data.name,
        items=[
            models.ShoppingListItem(product_id=item.product_id, quantity=item.quantity)
            for item in data.items
        ],
    )
    db.add(new_list)
    db.commit()
    db.refresh(new_list)
    return new_list


def list_lists(db: Session, user_id=None):
    query = db.query(models.ShoppingList)
    if user_id is not None:
        query = query.filter(models.ShoppingList.user_id == user_id)
    return query.order_by(models.ShoppingList.id).all()
