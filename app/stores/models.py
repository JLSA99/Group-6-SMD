"""Table of the stores module: stores."""

from sqlalchemy import Column, Integer, String

from app.database import Base


class Store(Base):
    __tablename__ = "stores"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, unique=True)
    website = Column(String(300))
