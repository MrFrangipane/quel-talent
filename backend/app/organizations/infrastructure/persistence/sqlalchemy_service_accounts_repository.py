from sqlalchemy.ext.asyncio import AsyncSession

from app.organizations.domain.models.service_accounts import Secret, SecretState, ServiceAccounts
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import ServiceAccountsORM
from app.shared.domain.services.secret_cipher import SecretCipher, SecretUnreadable
from app.shared.persistence.organization_scope import current_organization_id

_PLAIN = (
    "treasurer_email",
    "helloasso_organization",
    "helloasso_client_id",
    "mail_from_email",
    "mail_from_name",
)
_SECRETS = ("helloasso_client_secret", "brevo_api_key")


class SqlAlchemyServiceAccountsRepository(ServiceAccountsRepository):
    def __init__(self, session: AsyncSession, cipher: SecretCipher):
        self._session = session
        self._cipher = cipher

    async def _find(self) -> ServiceAccountsORM | None:
        return await self._session.get(ServiceAccountsORM, current_organization_id(self._session))

    async def get_accounts(self) -> ServiceAccounts:
        orm = await self._find()
        if orm is None:
            return ServiceAccounts()
        return ServiceAccounts(
            **{name: getattr(orm, name) for name in _PLAIN},
            **{name: self._decrypt(getattr(orm, f"{name}_encrypted")) for name in _SECRETS},
        )

    async def save_accounts(self, accounts: ServiceAccounts) -> None:
        orm = await self._find()
        if orm is None:
            orm = ServiceAccountsORM()
            self._session.add(orm)
        for name in _PLAIN:
            setattr(orm, name, getattr(accounts, name))
        for name in _SECRETS:
            secret: Secret = getattr(accounts, name)
            if secret.state is SecretState.MISSING:
                setattr(orm, f"{name}_encrypted", "")
            elif secret.state is SecretState.SAVED:
                setattr(orm, f"{name}_encrypted", self._cipher.encrypt(secret.value))
        await self._session.flush()

    def _decrypt(self, encrypted: str) -> Secret:
        if not encrypted:
            return Secret()
        try:
            return Secret.of(self._cipher.decrypt(encrypted))
        except SecretUnreadable:
            return Secret(state=SecretState.UNREADABLE)
