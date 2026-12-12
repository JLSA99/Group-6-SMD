"""Shopping Detective API.

Run it locally with:
    uv run uvicorn app.main:app --reload
or with Docker:
    docker compose up --build
Then open http://127.0.0.1:8000/docs to try the endpoints.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import config
from app.baskets import router as baskets_router
from app.database import Base, engine
from app.frontend import router as frontend_router
from app.prices import router as prices_router
from app.products import router as products_router
from app.purchases import router as purchases_router
from app.stores import router as stores_router
from app.users import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create the tables if they do not exist yet.
    # (Temporary: the Database shared job may replace this with migrations.)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Shopping Detective API", lifespan=lifespan)

# CORS: lets the web pages call this API from their own address (the nginx web container).
# Only the addresses in CORS_ORIGINS, only the methods we use, and only the headers the pages
# send: Content-Type, and Authorization (the login token). No cookies are used, so no
# credentials are allowed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
    max_age=600,
)

# Each module adds its router here:
app.include_router(users_router.router)
app.include_router(prices_router.router)
app.include_router(baskets_router.router)
app.include_router(products_router.router)
app.include_router(purchases_router.router)
app.include_router(stores_router.router)


@app.get("/health")
def health():
    return {"status": "ok"}


# Frontend (issue #14): the pages at /, /search, /product/{id}, ... and their
# CSS/JS at /static. Added after the API routes so /api/... always comes first.
app.include_router(frontend_router.router)
app.mount("/static", frontend_router.static_files, name="static")
# Any other address gets the app's "Page not found" page; /api and /static keep their answers.
app.add_exception_handler(StarletteHTTPException, frontend_router.not_found_page)
