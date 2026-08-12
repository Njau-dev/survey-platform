from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=3600,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provide one SQLAlchemy session per request."""
    with SessionLocal() as session:
        yield session


def check_database_connection() -> None:
    """Raise a SQLAlchemy error when the configured database is not reachable."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
