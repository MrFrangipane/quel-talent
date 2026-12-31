from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import settings
from app.shared.domain.services.email_sender import EmailSender
from app.shared.domain.services.rate_limiter import RateLimiter
from app.shared.domain.services.secret_cipher import SecretCipher
from app.shared.domain.services.template_renderer import TemplateRenderer
from app.shared.domain.services.unit_of_work import UnitOfWork
from app.shared.infrastructure.email.console_email_sender import ConsoleEmailSender
from app.shared.infrastructure.email.smtp_email_sender import SmtpEmailSender
from app.shared.infrastructure.rate_limiting.in_memory_rate_limiter import InMemoryRateLimiter
from app.shared.infrastructure.security.fernet_secret_cipher import FernetSecretCipher
from app.shared.infrastructure.templates.jinja_template_renderer import JinjaTemplateRenderer
from app.shared.persistence.sqlalchemy_database import async_session_factory
from app.shared.persistence.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWork


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """One transaction per HTTP request: commit on success, rollback on exception."""
    async with async_session_factory() as session:
        async with session.begin():
            yield session


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """For what lasts longer than a request, a socket above all: it opens short sessions of its own."""
    return async_session_factory


async def get_unit_of_work(session: Annotated[AsyncSession, Depends(get_db_session)]) -> UnitOfWork:
    return SqlAlchemyUnitOfWork(session)


# ── Stateless adapters (module-level singletons) ──────────────

_email_sender: EmailSender = (
    SmtpEmailSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username,
        password=settings.smtp_password,
        send_address=settings.smtp_send_address,
    )
    if settings.uses_smtp
    else ConsoleEmailSender(send_address=settings.smtp_send_address)
)

_template_renderer: TemplateRenderer = JinjaTemplateRenderer(Path(settings.resources_path) / "templates")


def get_email_sender() -> EmailSender:
    return _email_sender


def get_template_renderer() -> TemplateRenderer:
    return _template_renderer


_secret_cipher: SecretCipher = FernetSecretCipher(settings.usable_encryption_key)


def get_secret_cipher() -> SecretCipher:
    return _secret_cipher


_rate_limiter: RateLimiter = InMemoryRateLimiter()


def get_rate_limiter() -> RateLimiter:
    return _rate_limiter


def get_client_key(request: Request) -> str:
    """Client IP: the last X-Forwarded-For entry, the one our reverse proxy adds. The entries before it
    (and `request.client`, which uvicorn reads from the first one) can be made up by the client."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"
