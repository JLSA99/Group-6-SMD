"""Routes of the stores module, all under /api/stores."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.stores import models, schemas

router = APIRouter(prefix="/api/stores", tags=["stores"])


@router.post("", response_model=schemas.StoreOut, status_code=201)
def create_store(store: schemas.StoreCreate, db: Session = Depends(get_db)):
    # Two stores cannot have the same name.
    existing = db.query(models.Store).filter(models.Store.name == store.name).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="A store with this name already exists")

    new_store = models.Store(name=store.name, website=store.website)
    db.add(new_store)
    db.commit()
    db.refresh(new_store)
    return new_store


@router.get("", response_model=list[schemas.StoreOut])
def list_stores(db: Session = Depends(get_db)):
    return db.query(models.Store).all()
