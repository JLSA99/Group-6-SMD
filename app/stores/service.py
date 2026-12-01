"""Logic of the stores module (no HTTP here; the router handles that)."""

from sqlalchemy.orm import Session

from app.stores import models, schemas


def list_stores(db: Session):
    """All stores, sorted by name so the list is easy to read."""
    return db.query(models.Store).order_by(models.Store.name).all()


def get_store(db: Session, store_id: int):
    """One store by its id, or None if it does not exist."""
    return db.get(models.Store, store_id)


def get_store_by_name(db: Session, name: str):
    """One store by its name, or None. Used to stop two stores with the same name."""
    return db.query(models.Store).filter(models.Store.name == name).first()


def create_store(db: Session, data: schemas.StoreCreate):
    new_store = models.Store(**data.model_dump())
    db.add(new_store)
    db.commit()
    db.refresh(new_store)
    return new_store


def update_store(db: Session, store: models.Store, data: schemas.StoreUpdate):
    """Change only the fields the client sent."""
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(store, field, value)
    db.commit()
    db.refresh(store)
    return store


def delete_store(db: Session, store: models.Store):
    db.delete(store)
    db.commit()
