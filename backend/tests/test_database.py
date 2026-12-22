from sqlalchemy import text

from app.shared.persistence.sqlalchemy_database import engine


async def test_sqlite_enforces_foreign_keys():
    async with engine.connect() as connection:
        assert (await connection.execute(text("PRAGMA foreign_keys"))).scalar() == 1
    await engine.dispose()
