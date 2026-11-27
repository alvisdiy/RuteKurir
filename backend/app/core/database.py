from collections.abc import Generator
from typing import Literal

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> tuple[
    Literal["connected", "unavailable"],
    Literal["available", "unavailable"],
]:
    """Check PostgreSQL connectivity and PostGIS extension availability."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            postgis_row = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'postgis'")
            ).first()
            postgis_status: Literal["available", "unavailable"] = (
                "available" if postgis_row is not None else "unavailable"
            )
            return "connected", postgis_status
    except SQLAlchemyError:
        return "unavailable", "unavailable"
