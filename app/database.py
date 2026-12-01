"""Shared database setup: the connection of every table and the sessions.
Every module imports what it needs from here."""

# Step 1: Import the tools we need and the database address.
# First we bring in datetime and timezone, which we use later to get the current time.
# Then we import from SQLAlchemy (the library that talks to the database):
# create_engine to connect, event to run our own code when something happens
# (like a new connection opening), and DeclarativeBase and sessionmaker
# to define tables and open sessions.
# Finally we import DATABASE_URL, the "address" of our database, from app/config.py.
from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

# Step 2: SQLite needs this extra option to work with FastAPI.
# We start with an empty set of extra settings.
# Then we check if the database address starts with "sqlite".
# If it does, we add a setting that lets different parts of the app share the same connection,
# because SQLite blocks that by default. For other databases, the settings stay empty.
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

# Step 3: Connect to the database and prepare a way to open sessions with it.
# First we create the engine, the app's one connection to the database,
# using the address and the extra settings from Step 2.
# pool_pre_ping=True makes the engine check that a connection still works before using it,
# like saying "hello, are you there?" first. If it doesn't answer, it opens a new one.
# Then we create SessionLocal, a "session maker": every time we call SessionLocal()
# we get a new session (a conversation with the database).
# With autocommit=False, changes are only saved when we call db.commit(),
# and with autoflush=False they are not sent to the database too early.
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


# Step 4: Turn on foreign key checks in SQLite.
# A foreign key is a link from one table to another, for example a product that
# belongs to a store. The database should stop us from linking to a store that doesn't exist.
# PostgreSQL always checks this, but SQLite only does it if we ask.
# The line starting with @ tells SQLAlchemy to run this function every time
# a new connection to the database is opened.
# Inside, if we are using SQLite, we open a cursor (a tool to send commands),
# send the command that switches foreign key checks on, and then close the cursor.
@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite ignores foreign keys unless we switch them on. PostgreSQL always checks them."""
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()


# Step 5: Create the base class that every table is built from.
# Base is an empty class that comes from SQLAlchemy's DeclarativeBase.
# Every table in the app is written as a class that starts from Base,
# for example class User(Base).
# That way SQLAlchemy keeps a list of all our tables and knows how to create them in the database.
class Base(DeclarativeBase):
    """Every table of every module inherits from this class."""


# Step 6: Get the current date and time in UTC.
# When this function is called, it asks Python for the current date and time
# and marks it as UTC (one world time that is the same in every country).
# It then returns that value, so all saved dates use the same time.
def utc_now():
    """Current date and time in UTC (all timestamps are stored in UTC)."""
    return datetime.now(timezone.utc)


# Step 7: Give each request its own session, and close it when the request is done.
# Each time someone calls our API, FastAPI runs this function.
# First it opens a new session with SessionLocal().
# Then "yield" hands that session to the code that handles the request
# and waits there until the request is done.
# Finally, the "finally" part always runs, even if there was an error,
# and closes the session so it doesn't stay open.
def get_db():
    """Open a database session for one request and close it at the end."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
