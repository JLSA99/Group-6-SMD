"""Tests of the shared database setup."""

# Step 1: Import the tools we need for the tests.
# First we import pytest, the tool that finds and runs our tests.
# Then we import from SQLAlchemy:
# Column, Integer and ForeignKey to describe the columns of a table
# (ForeignKey is a column that points to a row in another table),
# MetaData and Table to build small tables by hand, insert to add a row to a table,
# and inspect to look inside the database and see which tables exist.
# IntegrityError is the error the database gives when we break one of its rules,
# for example pointing to a row that doesn't exist.
# Finally we import Base and engine from app/database.py,
# which are the two things we want to test.
import pytest
from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table, insert, inspect
from sqlalchemy.exc import IntegrityError

from app.database import Base, engine


# Common base
# Step 2: Create a small table that only exists for this test.
# We write a class called Shelf that starts from Base,
# just like every real table in the app.
# We give it the name "base_test_shelves" in the database and one column, id,
# which is a whole number and the main key of each row.
# Because it starts from Base, SQLAlchemy adds it to its list of tables.
class Shelf(Base):
    """A table only for these tests, to check that Base creates real tables."""

    __tablename__ = "base_test_shelves"
    id = Column(Integer, primary_key=True)


# Step 3: Check that Base really creates the table in the database.
# First we ask Base to create every table on its list in the database,
# using the engine (our connection).
# Then we use inspect to get the names of all the tables that now exist in the database.
# Finally, "assert" checks that "base_test_shelves" is one of them:
# if it is, the test passes, and if not, the test fails.
def test_base_creates_the_tables_of_its_models():
    Base.metadata.create_all(engine)
    assert "base_test_shelves" in inspect(engine).get_table_names()


# ---------- Foreign keys ----------
# It makes two tiny tables, parents and children. Each child points to a parent.
# Then it tries to save a child pointing to parent 999, which doesn't exist.
# pytest.raises(IntegrityError) means the test only passes if the database refuses that row.
# Try it: change ON to OFF in database.py, run pytest and watch this test fail,
# then change it back. That's a great thing to show in the review.

# Step 4: Create two small linked tables that only exist for this test.
# First we make fk_metadata, a separate list of tables just for this test,
# so these tables are not added to Base's list with the real tables of the app.
# Then we build a "parents" table with one column, id.
# Finally we build a "children" table with its own id and a parent_id column.
# parent_id is a foreign key: it must point to the id of a row in the parents table,
# and nullable=False means it can never be left empty.
fk_metadata = MetaData()
parents = Table("fk_test_parents", fk_metadata, Column("id", Integer, primary_key=True))
children = Table(
    "fk_test_children",
    fk_metadata,
    Column("id", Integer, primary_key=True),
    Column("parent_id", Integer, ForeignKey("fk_test_parents.id"), nullable=False),
)


# Step 5: Check that the database refuses a child whose parent doesn't exist.
# First we delete the two test tables if they are left over from an earlier run,
# and create them again so we start clean.
# Then we try to add a child that points to parent 999, which doesn't exist.
# engine.begin() opens a connection to do this and saves the change if nothing goes wrong.
# pytest.raises(IntegrityError) says "we expect the database to refuse this":
# the test passes only if the database raises that error.
# This proves the foreign key checks from app/database.py are switched on.
def test_a_row_needs_an_existing_parent():
    fk_metadata.drop_all(engine)
    fk_metadata.create_all(engine)
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(insert(children), {"parent_id": 999})
