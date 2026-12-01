"""Database engine, session, and base model for SQLAlchemy with resilient fallback."""

import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

logger = logging.getLogger("nutriwise")

# Determine initial database URL and dialect
_db_url = settings.DATABASE_URL
_connect_args = {}
if _db_url.startswith("postgresql://"):
    _db_url = _db_url.replace("postgresql://", "postgresql+psycopg://", 1)
    _connect_args["connect_timeout"] = 3
elif _db_url.startswith("sqlite"):
    _connect_args["check_same_thread"] = False
else:
    _connect_args["connect_timeout"] = 3


Base = declarative_base()


def _create_engine_with_fallback(primary_url: str, connect_args: dict):
    """Attempt connecting to primary PostgreSQL; fallback to local SQLite for development if unreachable."""
    try:
        eng = create_engine(
            primary_url,
            pool_pre_ping=True,
            pool_size=20,
            max_overflow=30,
            pool_timeout=30,
            connect_args=connect_args,
        )
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return eng, primary_url
    except Exception as exc:
        if settings.ENVIRONMENT != "production":
            logger.warning("Primary database (%s) unreachable: %s", primary_url.split("@")[-1], exc)
            logger.info("Engaging SQLite development fallback database: %s", settings.SQLITE_FALLBACK_URL)
            fallback_eng = create_engine(
                settings.SQLITE_FALLBACK_URL,
                connect_args={"check_same_thread": False},
                pool_pre_ping=True,
            )
            return fallback_eng, settings.SQLITE_FALLBACK_URL
        # In production, re-raise to fail fast
        raise


engine, active_db_url = _create_engine_with_fallback(_db_url, _connect_args)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Dependency that yields a database session and closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> bool:
    """Test the database connection. Returns True if connected."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
