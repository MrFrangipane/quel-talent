import io
import os
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["MAILING_WORKER_ENABLED"] = "false"  # tests run the queue themselves
for _name in ("AUTH0_DOMAIN", "SMTP_HOST"):
    os.environ[_name] = ""
os.environ["ENCRYPTION_KEY"] = "test-encryption-key"

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.config import settings  # noqa: E402
from app.finance.dependencies import get_document_storage  # noqa: E402
from app.finance.infrastructure.files.local_document_storage import LocalDocumentStorage  # noqa: E402
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import IncomeTypeORM, ProofStateORM  # noqa: E402
from app.identity.dependencies import get_identity_provider  # noqa: E402
from app.identity.infrastructure.auth.mock_identity_provider import DEV_PASSWORD, MockIdentityProvider  # noqa: E402
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import MembershipORM, UserORM  # noqa: E402
from app.mailing.domain.services.mail_sender import (  # noqa: E402
    MailAccount,
    MailAccounts,
    MailIdentity,
    MailSender,
)
from app.main import app  # noqa: E402
from app.media.dependencies import get_media_storage  # noqa: E402
from app.media.infrastructure.files.local_media_storage import LocalMediaStorage  # noqa: E402
from app.moodboard.dependencies import get_moodboard_image_storage  # noqa: E402
from app.moodboard.infrastructure.files.local_image_storage import LocalImageStorage  # noqa: E402
from app.organizations.dependencies import get_logo_storage, get_ticketing_catalog  # noqa: E402
from app.organizations.infrastructure.files.local_logo_storage import LocalLogoStorage  # noqa: E402
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import (  # noqa: E402
    OrganizationORM,
    ServiceAccountsORM,
)
from app.shared.dependencies import (  # noqa: E402
    get_db_session,
    get_email_sender,
    get_rate_limiter,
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
    ] + [IncomeTypeORM(name="Vente", emoji="💳")]


ADMIN = "admin@quel-talent.local"
TREASURER = "tresorier@quel-talent.local"
MEMBER = "membre@quel-talent.local"
ORGANIZER = "organisateur@quel-talent.local"
COMMUNICATION = "communication@quel-talent.local"
NEWCOMER = "nouveau@quel-talent.local"
TREASURY = "tresorerie@quel-talent.local"  # receives the expense reports

# The organization of every test, which its requests name in this header. Another: `other_organization`.
SLUG = "festival"
JOIN_SECRET = "join-festival"
ORGANIZATION = {"X-Organization": SLUG}
ALL_ROLES = ["staff", "organizer", "communication", "accountant", "admin"]


@pytest.fixture
async def session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    enforce_sqlite_foreign_keys(engine)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    # For the tests' own queries. Those of the app start without an organization: see `client`.
    factory = async_sessionmaker(engine, expire_on_commit=False, info={"organization_id": 1})
    async with factory() as session, session.begin():
        session.add(OrganizationORM(id=1, name="Quel Talent !", slug=SLUG, join_secret=JOIN_SECRET))
        await session.flush()
        session.add_all(_reference_data())
        session.add(ServiceAccountsORM(treasurer_email=TREASURY))
    yield factory
    await engine.dispose()


@pytest.fixture
def email_sender() -> ConsoleEmailSender:
    return ConsoleEmailSender(send_address="noreply@test.local")


@pytest.fixture
def rate_limiter() -> InMemoryRateLimiter:
    return InMemoryRateLimiter()


@pytest.fixture
def app_session_factory(session_factory):
    """The sessions of the app itself: they work for no organization until a request says which."""
    return async_sessionmaker(session_factory.kw["bind"], expire_on_commit=False)


@pytest.fixture
async def client(app_session_factory, email_sender, rate_limiter, tmp_path):
    async def _session():
        async with app_session_factory() as session, session.begin():
            yield session

    storage = LocalDocumentStorage(tmp_path / "uploads", Path(settings.resources_path))
    app.dependency_overrides[get_db_session] = _session
    app.dependency_overrides[get_identity_provider] = MockIdentityProvider
    app.dependency_overrides[get_ticketing_catalog] = DemoHelloAssoCatalog
    app.dependency_overrides[get_email_sender] = lambda: email_sender
    app.dependency_overrides[get_document_storage] = lambda: storage
    app.dependency_overrides[get_media_storage] = lambda: LocalMediaStorage(tmp_path / "uploads")
    app.dependency_overrides[get_moodboard_image_storage] = lambda: LocalImageStorage(tmp_path / "uploads")
    app.dependency_overrides[get_logo_storage] = lambda: LocalLogoStorage(tmp_path / "uploads")
    app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()


async def login(client: AsyncClient, email: str) -> dict[str, str]:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": DEV_PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}", **ORGANIZATION}


async def join(client: AsyncClient, email: str) -> dict[str, str]:
    """A member without any role."""
    headers = await login(client, email)
    response = await client.post(f"/api/v1/join/{JOIN_SECRET}", headers=headers)
    assert response.status_code == 200, response.text
    return headers


@pytest.fixture
async def admin(client, session_factory) -> dict[str, str]:
    """The first user to log in, so a superuser, with every role in the organization."""
    headers = await login(client, ADMIN)
    async with session_factory() as session, session.begin():
        user_id = await session.scalar(select(UserORM.id).where(UserORM.email == ADMIN))
        session.add(MembershipORM(user_id=user_id, organization_id=1, roles=ALL_ROLES))
    return headers


async def grant(
    client: AsyncClient, admin_headers: dict[str, str], email: str, roles: list[str]
) -> dict[str, str]:
    headers = await join(client, email)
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
    """An event with one edition linked to the demo HelloAsso event, two departments, one expense type."""
    event = (
        await client.post("/api/v1/events", headers=admin, json={"name": "Festival", "emoji": "🎪"})
    ).json()
    edition = (
        await client.post(
            f"/api/v1/events/{event['id']}/editions",
            headers=admin,
            json={"name": "2026", "date": "2026-03-14"},
        )
    ).json()
    await client.put(
        f"/api/v1/editions/{edition['id']}/helloasso",
        headers=admin,
        json={"helloasso_slugs": ["demo-week-end"]},
    )
    bar = (
        await client.post("/api/v1/departments", headers=admin, json={"name": "Bar", "emoji": "🍺"})
    ).json()
    tech = (
        await client.post("/api/v1/departments", headers=admin, json={"name": "Technique", "emoji": "⚡"})
    ).json()
    food = (
        await client.post("/api/v1/expense-types", headers=admin, json={"name": "Courses", "emoji": "🛒"})
    ).json()
    return {
        "event_id": event["id"],
        "edition_id": edition["id"],
        "bar_id": bar["id"],
        "tech_id": tech["id"],
        "expense_type_id": food["id"],
    }


class FixedMailAccounts(MailAccounts):
    """The same account for every organization."""

    def __init__(self, sender: MailSender, identity: MailIdentity):
        self._account = MailAccount(sender, identity)

    async def get_account(self, organization_id: int) -> MailAccount:
        return self._account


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
