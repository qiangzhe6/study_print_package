from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


@lru_cache(maxsize=1)
def _session_factory():
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def SessionLocal():
    """Create a DB session lazily so app modules can be imported without libpq."""
    return _session_factory()()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
