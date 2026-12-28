import io
import os
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["MAILING_WORKER_ENABLED"] = "false"  # tests run the queue themselves
for _name in ("AUTH0_DOMAIN", "HELLOASSO_CLIENT_ID", "SMTP_HOST", "BREVO_API_KEY"):
    os.environ[_name] = ""
os.environ["ORGANIZATION_EMAIL_ADDRESS"] = "tresorerie@quel-talent.local"  # not the one of a local .env

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.config import settings  # noqa: E402
from app.finance.dependencies import get_document_storage  # noqa: E402
from app.finance.infrastructure.files.local_document_storage import LocalDocumentStorage  # noqa: E402
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import IncomeTypeORM, ProofStateORM  # noqa: E402
from app.identity.dependencies import get_identity_provider  # noqa: E402
from app.identity.infrastructure.auth.mock_identity_provider import DEV_PASSWORD, MockIdentityProvider  # noqa: E402
from app.main import app  # noqa: E402
from app.media.dependencies import get_media_storage  # noqa: E402
from app.media.infrastructure.files.local_media_storage import LocalMediaStorage  # noqa: E402
from app.shared.dependencies import (  # noqa: E402
    get_db_session,
    get_email_sender,
    get_rate_limiter,  # noqa: E402
    get_ticketing_catalog,
)
from app.shared.infrastructure.email.console_email_sender import ConsoleEmailSender  # noqa: E402
from app.shared.infrastructure.helloasso.demo_helloasso_catalog import DemoHelloAssoCatalog  # noqa: E402
from app.shared.infrastructure.rate_limiting.in_memory_rate_limiter import InMemoryRateLimiter  # noqa: E402
from app.shared.persistence.sqlalchemy_database import Base, enforce_sqlite_foreign_keys  # noqa: E402


def _reference_data() -> list:
    """Same reference data as migration 0001."""
    flags = (
        "allow_manual_assignation",
        "require_comment",
        "valid_for_budget",
        "valid_for_report",
        "mark_as_paid",
        "is_default",
        "editable_by_owner",
    )
    states = [
        (1, "En attente", "warn", (True, False, True, False, False, True, True)),
        (2, "Validé", "info", (True, False, True, True, False, False, False)),
        (3, "Payé", "success", (False, False, True, True, True, False, False)),
        (4, "Rejeté", "danger", (True, True, False, False, False, False, True)),
    ]
    return [
        ProofStateORM(
            id=state_id,
            name=name,
            color=color,
            description="",
            icon="pi pi-circle",
            **dict(zip(flags, values, strict=True)),
        )
        for state_id, name, color, values in states
    ] + [IncomeTypeORM(name="Vente", icon="pi pi-credit-card")]


ADMIN = "admin@quel-talent.local"
TREASURER = "tresorier@quel-talent.local"
MEMBER = "membre@quel-talent.local"
ORGANIZER = "organisateur@quel-talent.local"
COMMUNICATION = "communication@quel-talent.local"
NEWCOMER = "nouveau@quel-talent.local"


@pytest.fixture
async def session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    enforce_sqlite_foreign_keys(engine)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session, session.begin():
        session.add_all(_reference_data())
    yield factory
    await engine.dispose()


@pytest.fixture
def email_sender() -> ConsoleEmailSender:
    return ConsoleEmailSender(send_address="noreply@test.local")


@pytest.fixture
def rate_limiter() -> InMemoryRateLimiter:
    return InMemoryRateLimiter()


@pytest.fixture
async def client(session_factory, email_sender, rate_limiter, tmp_path):
    async def _session():
        async with session_factory() as session, session.begin():
            yield session

    storage = LocalDocumentStorage(tmp_path / "uploads", Path(settings.resources_path))
    app.dependency_overrides[get_db_session] = _session
    app.dependency_overrides[get_identity_provider] = MockIdentityProvider
    app.dependency_overrides[get_ticketing_catalog] = DemoHelloAssoCatalog
    app.dependency_overrides[get_email_sender] = lambda: email_sender
    app.dependency_overrides[get_document_storage] = lambda: storage
    app.dependency_overrides[get_media_storage] = lambda: LocalMediaStorage(tmp_path / "uploads")
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()


async def login(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": DEV_PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def admin(client) -> dict[str, str]:
    """The first user to log in: every role."""
    return await login(client, ADMIN)


async def grant(
    client: AsyncClient, admin_headers: dict[str, str], email: str, roles: list[str]
) -> dict[str, str]:
    headers = await login(client, email)
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    response = await client.put(
        f"/api/v1/users/{me['id']}",
        headers=admin_headers,
        json={
            "name": me["name"] or "Prénom",
            "surname": me["surname"] or "Nom",
            "roles": roles,
            "is_active": True,
        },
    )
    assert response.status_code == 200, response.text
    return headers


@pytest.fixture
async def member(client, admin) -> dict[str, str]:
    return await grant(client, admin, MEMBER, ["staff"])


@pytest.fixture
async def organizer(client, admin) -> dict[str, str]:
    return await grant(client, admin, ORGANIZER, ["staff", "organizer"])


@pytest.fixture
async def communication(client, admin) -> dict[str, str]:
    """This role alone, to check it is enough for the invitees and mailings."""
    return await grant(client, admin, COMMUNICATION, ["communication"])


@pytest.fixture
async def treasurer(client, admin) -> dict[str, str]:
    return await grant(client, admin, TREASURER, ["staff", "accountant"])


@pytest.fixture
async def setup_data(client, admin) -> dict[str, int]:
    """An event with one occurrence linked to the demo HelloAsso event, two departments, one expense type."""
    event = (
        await client.post("/api/v1/events", headers=admin, json={"name": "Festival", "emoji": "🎪"})
    ).json()
    occurrence = (
        await client.post(
            f"/api/v1/events/{event['id']}/occurrences",
            headers=admin,
            json={"name": "2026", "date": "2026-03-14"},
        )
    ).json()
    await client.put(
        f"/api/v1/occurrences/{occurrence['id']}/helloasso",
        headers=admin,
        json={"helloasso_slugs": ["demo-week-end"]},
    )
    bar = (
        await client.post("/api/v1/departments", headers=admin, json={"name": "Bar", "icon": "pi pi-star"})
    ).json()
    tech = (
        await client.post(
            "/api/v1/departments", headers=admin, json={"name": "Technique", "icon": "pi pi-bolt"}
        )
    ).json()
    food = (
        await client.post(
            "/api/v1/expense-types", headers=admin, json={"name": "Courses", "icon": "pi pi-shop"}
        )
    ).json()
    return {
        "event_id": event["id"],
        "occurrence_id": occurrence["id"],
        "bar_id": bar["id"],
        "tech_id": tech["id"],
        "expense_type_id": food["id"],
    }


def section(text: str) -> str:
    """One block of text."""
    return f"<mj-section><mj-column><mj-text>{text}</mj-text></mj-column></mj-section>"


def email(*sections: str) -> str:
    return f"<mj-body>{''.join(sections)}</mj-body>"


def mjml(text: str) -> str:
    """A whole email template: one block of text."""
    return email(section(text))


def png_bytes(width: int = 40, height: int = 30) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (200, 30, 90)).save(buffer, format="PNG")
    return buffer.getvalue()
