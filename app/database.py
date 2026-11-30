"""Database connection and the common base of every model.

PROVISIONAL: the shared database setup belongs to the Database shared job
(Sara F.). This file only exists so the modules can run; Sara can replace it.
"""

from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

# SQLite needs this extra option to work with FastAPI.
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

# All the tables (models) inherit from this class.
Base = declarative_base()


def utc_now():
    """Current date and time in UTC (all timestamps are stored in UTC)."""
    return datetime.now(timezone.utc)


def get_db():
    """Open a database session for one request and close it at the end."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
