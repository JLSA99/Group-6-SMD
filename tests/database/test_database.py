"""Tests of the shared database setup."""

# Step 1: Import the tools we need for the test.
# First we import from SQLAlchemy: Column and Integer to describe a column of a table,
# and inspect to look inside the database and see which tables exist.
# Then we import Base and engine from app/database.py,
# which are the two things we want to test.
from sqlalchemy import Column, Integer, inspect

from app.database import Base, engine


# Common base
# Step 2: Create a small table that only exists for this test.
# We write a class called Shelf that starts from Base,
# just like every real table in the app.
# çWe give it the name "base_test_shelves" in the database and one column, id,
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
