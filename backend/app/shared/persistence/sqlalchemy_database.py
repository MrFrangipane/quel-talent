from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    """Declarative base shared by every context's ORM classes."""


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    # SQLite ignores foreign keys unless asked; Postgres always enforces them.
    if dbapi_connection.__class__.__module__.startswith(("sqlite3", "aiosqlite")):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# Postgres on the VPS allows 50 connections shared by every app: at most 5 per worker.
_pool_options = {} if settings.database_url.startswith("sqlite") else {"pool_size": 5, "max_overflow": 0}
engine = create_async_engine(settings.database_url, echo=False, **_pool_options)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
