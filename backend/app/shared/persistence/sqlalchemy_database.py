from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    """Declarative base shared by every context's ORM classes."""


def enforce_sqlite_foreign_keys(engine: AsyncEngine) -> None:
    """SQLite ignores foreign keys unless asked; Postgres always enforces them.

    Not for Alembic's engine: its SQLite migrations rebuild tables, which needs them off."""
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine.sync_engine, "connect")
    def _enable(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# At most 5 connections per worker, as the Postgres server may be shared with other apps.
_pool_options = {} if settings.database_url.startswith("sqlite") else {"pool_size": 5, "max_overflow": 0}
engine = create_async_engine(settings.database_url, echo=False, **_pool_options)
enforce_sqlite_foreign_keys(engine)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
