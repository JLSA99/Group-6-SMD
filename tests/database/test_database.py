"""Tests of the shared database setup."""

# Step 1: Import the tools we need for the tests.
# Decimal stores exact numbers like 0.10. pytest runs our tests.
# SQLAlchemy lets us build small test tables and read and save rows.
# IntegrityError is the error the database gives when we break one of its rules.
# Base, Money, SessionLocal, TimestampMixin and engine come from app/database.py:
# they are what we want to test.
from decimal import Decimal

import pytest
from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table, insert, inspect, select
from sqlalchemy.exc import IntegrityError

from app.database import Base, Money, SessionLocal, TimestampMixin, engine


# ---------- Common base ----------
# Step 2: Create a small table that only exists for this test.
# Shelf is built from Base, just like every real table in the app.
class Shelf(Base):
    """A table only for these tests, to check that Base creates real tables."""

    __tablename__ = "base_test_shelves"
    id = Column(Integer, primary_key=True)


# Step 3: Check that Base really creates the table.
# We create all the tables, then check that "base_test_shelves" is in the database.
def test_base_creates_the_tables_of_its_models():
    Base.metadata.create_all(engine)
    assert "base_test_shelves" in inspect(engine).get_table_names()


# ---------- Foreign keys ----------

# Step 4: Create the parents and children tables.
# They get their own MetaData (list of tables), so they stay out of the real app.
# parent_id must point to a real parent and can't be empty.
fk_metadata = MetaData()
parents = Table("fk_test_parents", fk_metadata, Column("id", Integer, primary_key=True))
children = Table(
    "fk_test_children",
    fk_metadata,
    Column("id", Integer, primary_key=True),
    Column("parent_id", Integer, ForeignKey("fk_test_parents.id"), nullable=False),
)


# Step 5: Check that a child needs a real parent.
# We start with fresh tables, then try to save a child of parent 999 and expect an error.
def test_a_row_needs_an_existing_parent():
    fk_metadata.drop_all(engine)
    fk_metadata.create_all(engine)
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(insert(children), {"parent_id": 999})


# ---------- Money ----------

# Step 6: Create a small table with a Money column, only for these tests.
money_table = Table(
    "money_tests", MetaData(), Column("id", Integer, primary_key=True), Column("amount", Money)
)


# Step 7: Check that Money gives back exact numbers.
# We save 0.10 and 0.20, read them back and check they are Decimals that add up to exactly 0.30.
def test_money_comes_back_as_an_exact_decimal():
    money_table.drop(engine, checkfirst=True)
    money_table.create(engine)
    with engine.begin() as connection:
        connection.execute(insert(money_table), [{"amount": Decimal("0.10")}, {"amount": "0.20"}])
        amounts = connection.scalars(select(money_table.c.amount)).all()

    assert all(isinstance(amount, Decimal) for amount in amounts)
    assert sum(amounts) == Decimal("0.30")  # with floats it would be 0.30000000000000004


# Step 8: Check that Money accepts normal prices like 12.50 euros and 12 euros.
# We save them as text and as a whole number, and get back Decimals with 2 decimals.
def test_money_accepts_normal_prices():
    money_table.drop(engine, checkfirst=True)
    money_table.create(engine)
    with engine.begin() as connection:
        connection.execute(insert(money_table), [{"amount": "12.50"}, {"amount": 12}])
        amounts = connection.scalars(select(money_table.c.amount).order_by(money_table.c.id)).all()

    assert amounts == [Decimal("12.50"), Decimal("12.00")]


# Step 9: Check that Money refuses a float like 9.99.
def test_money_refuses_a_float():
    with pytest.raises(TypeError):
        Money().process_bind_param(9.99, engine.dialect)


# Step 10: Check that Money refuses more than 2 decimals, like 9.999.
def test_money_refuses_fractions_of_a_cent():
    with pytest.raises(ValueError):
        Money().process_bind_param(Decimal("9.999"), engine.dialect)


def test_money_refuses_negative_amounts():
    with pytest.raises(ValueError):
        Money().process_bind_param(Decimal("-1.00"), engine.dialect)


def test_money_accepts_zero():
    assert Money().process_bind_param(Decimal("0.00"), engine.dialect) == Decimal("0.00")


# ---------- Timestamps ----------
# Step 11: Create a small table with created and updated dates, only for this test.
# Note is built from TimestampMixin and Base, just like a real table that needs dates.
class Note(TimestampMixin, Base):
    """A table only for this test, to check the mixin adds both dates."""

    __tablename__ = "timestamp_test_notes"
    id = Column(Integer, primary_key=True)


# Step 12: Check that the dates are filled in automatically.
# We save one note without giving it any dates, then check both dates were filled in.
def test_timestamps_are_filled_when_a_row_is_saved():
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        note = Note()
        session.add(note)
        session.commit()
        assert note.created_at is not None
        assert note.updated_at is not None
