import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.config import settings
from app.content.infrastructure.persistence import sqlalchemy_content_orm  # noqa: F401
from app.departments.infrastructure.persistence import sqlalchemy_department_orm  # noqa: F401
from app.events.infrastructure.persistence import sqlalchemy_event_orm  # noqa: F401
from app.finance.infrastructure.persistence import sqlalchemy_finance_orm  # noqa: F401
from app.identity.infrastructure.persistence import sqlalchemy_user_orm  # noqa: F401
from app.mailing.infrastructure.persistence import sqlalchemy_mailing_orm  # noqa: F401
from app.media.infrastructure.persistence import sqlalchemy_media_orm  # noqa: F401
from app.moodboard.infrastructure.persistence import sqlalchemy_moodboard_orm  # noqa: F401

# Import EVERY ORM module so Base.metadata is complete.
from app.organizations.infrastructure.persistence import sqlalchemy_organization_orm  # noqa: F401
from app.planning.infrastructure.persistence import sqlalchemy_planning_orm  # noqa: F401
from app.shared.persistence.sqlalchemy_database import Base
from app.surveys.infrastructure.persistence import sqlalchemy_survey_orm  # noqa: F401
from app.ticketing.infrastructure.persistence import sqlalchemy_attendee_orm  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
