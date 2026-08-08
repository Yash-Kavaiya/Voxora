"""SQLAlchemy base and metadata."""
from sqlalchemy.orm import DeclarativeBase, MappedAsDataclass


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all ORM models."""
    pass
