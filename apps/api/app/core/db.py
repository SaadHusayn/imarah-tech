from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_settings = get_settings()

# Supabase's transaction pooler (port 6543, PgBouncer) cannot keep server-side prepared
# statements between transactions, so psycopg must not create them there.
_connect_args = {"prepare_threshold": None} if ":6543/" in _settings.database_url else {}

engine = create_engine(
    _settings.database_url,
    pool_pre_ping=True,
    pool_size=5,  # free hosted Postgres plans allow few connections
    max_overflow=5,
    pool_recycle=1800,
    hide_parameters=_settings.is_production,  # no CNICs/phones in error logs
    connect_args=_connect_args,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Request-scoped session. Services commit explicitly; anything uncommitted is rolled back."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
