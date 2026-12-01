"""Shared database setup: the connection of every table and the sessions.
Every module imports what it needs from here."""

# Step 1: Import the tools we need.
# datetime and timezone give us the current time. Decimal stores exact numbers like 1.10.
# SQLAlchemy is the library that talks to the database.
# DATABASE_URL is the "address" of our database, set in app/config.py.
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.config import DATABASE_URL

# Step 2: Add an extra setting for SQLite.
# By default, SQLite only lets one part of the app use a connection.
# FastAPI needs to share it, so if we use SQLite we turn that limit off.
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

# Step 3: Connect to the database.
# engine is our connection to the database. pool_pre_ping checks it still works before using it.
# SessionLocal opens sessions: a session is like a conversation with the database.
# Nothing is saved until we call db.commit().
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


# Step 4: Make SQLite check links between tables.
# A foreign key links two tables, like a product that belongs to a store.
# The database should refuse a link to a store that doesn't exist.
# PostgreSQL always checks this, SQLite only if we ask, so we ask every time we connect.
@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite ignores foreign keys unless we switch them on. PostgreSQL always checks them."""
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()


# Step 5: Create the starting point for every table.
# Every table in the app is a class built from Base, for example class User(Base).
# That's how SQLAlchemy knows which tables to create.
class Base(DeclarativeBase):
    """Every table of every module inherits from this class."""


# Step 6: Create Money, a column type for prices.
# In the database it's a number with up to 12 digits, 2 of them after the point.
# When saving, it refuses floats and amounts with more than 2 decimals (like 9.999).
# When reading, it always gives back a Decimal with 2 decimals.
# Other files just write price = Column(Money, nullable=False) to use these rules.
class Money(TypeDecorator):
    """Money: Decimal in Python, NUMERIC(12, 2) in the database, never a float."""

    impl = Numeric(12, 2)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Python to database: check the amount before it is saved."""
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError("Money must be a Decimal, an int or a string, never a float")
        amount = Decimal(value)
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError(f"Money has at most 2 decimals, got {value}")
        if amount < 0:
            raise ValueError(f"Money cannot be negative, got {value}")
        return amount

    def process_result_value(self, value, dialect):
        """Database to Python: always a Decimal with 2 decimals."""
        if value is None:
            return None
        return Decimal(str(value)).quantize(Decimal("0.01"))


# Step 7: Get the current date and time in UTC.
# UTC is one world time, so all saved dates match no matter the country.
def utc_now():
    """Current date and time in UTC (all timestamps are stored in UTC)."""
    return datetime.now(timezone.utc)


# Step 8: Add created and updated dates to any table.
# Almost every table needs to know when a row was created and when it was last changed.
class TimestampMixin:
    """Adds created_at and updated_at (UTC) to a table: class Store(TimestampMixin, Base)."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


# Step 9: Give each request its own session.
# Each time someone calls our API, we open a session, hand it over with yield,
# and always close it at the end, even if something went wrong.
def get_db():
    """Open a database session for one request and close it at the end."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
