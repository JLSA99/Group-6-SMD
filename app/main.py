from fastapi import FastAPI

from app.database import Base, engine
from app.products.router import router as products_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Shopping Detective API")

app.include_router(products_router, prefix="/api/products", tags=["products"])