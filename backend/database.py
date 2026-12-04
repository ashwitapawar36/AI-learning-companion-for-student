"""SQLAlchemy database engine, session factory, and connectivity check utility."""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for future SQLAlchemy ORM models."""


def create_db_engine() -> Engine:
    """Create the SQLAlchemy engine from validated settings."""
    settings = get_settings()
    return create_engine(
        settings.sqlalchemy_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine: Engine | None = None) -> None:
    """Create missing database tables idempotently without conflicting with Alembic."""
    import backend.models  # noqa: F401  Ensure all ORM models are registered on Base.metadata

    db_engine = target_engine or engine
    if inspect(db_engine).has_table("alembic_version"):
        logger.info("Alembic-managed schema detected; skipping Base.metadata.create_all.")
        return
    Base.metadata.create_all(bind=db_engine)


def check_database_connection(target_engine: Engine | None = None) -> tuple[bool, str]:
    """Execute a lightweight SELECT 1 check against PostgreSQL."""
    db_engine = target_engine or engine
    try:
        with db_engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()
        if result == 1:
            return True, "Database connection successful."
        return False, "Unexpected database health check response."
    except SQLAlchemyError as exc:
        logger.error("Database connectivity check failed: %s", type(exc).__name__)
        return False, "Database connection unavailable."
    except Exception as exc:
        logger.error("Unexpected error during database check: %s", type(exc).__name__)
        return False, "Database connection unavailable."
