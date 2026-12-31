from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.mailing.domain.services.mail_sender import (
    MailAccount,
    MailAccountError,
    MailAccounts,
    MailIdentity,
    MailSender,
    OutgoingMail,
)
from app.mailing.infrastructure.brevo.brevo_mail_sender import BrevoMailSender
from app.mailing.infrastructure.console.console_mail_sender import ConsoleMailSender
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.models.service_accounts import SecretState, ServiceAccounts
from app.organizations.infrastructure.persistence.sqlalchemy_organization_repository import (
    SqlAlchemyOrganizationRepository,
)
from app.organizations.infrastructure.persistence.sqlalchemy_service_accounts_repository import (
    SqlAlchemyServiceAccountsRepository,
)
from app.shared.domain.services.secret_cipher import SecretCipher
from app.shared.persistence.organization_scope import enter_organization


class UnreadableKeyMailSender(MailSender):
    """The key was encrypted with another server key. Sending fails: logging the emails instead would count
    them as sent."""

    name = "Brevo"
    delivers = True

    async def send(self, mail: OutgoingMail) -> None:
        raise MailAccountError(
            "La clé Brevo ne peut plus être lue : un administrateur doit la saisir à nouveau"
        )


class MailAccountFactory:
    def __init__(self, brevo_host: str, default_from_email: str):
        self._brevo_host = brevo_host
        self._default_from_email = default_from_email
        self._console = ConsoleMailSender()

    def build(self, organization: Organization, accounts: ServiceAccounts) -> MailAccount:
        return MailAccount(
            self._console if organization.is_sandbox else self._sender(accounts),
            MailIdentity(
                email=accounts.mail_from_email or self._default_from_email,
                name=accounts.mail_from_name or organization.name,
            ),
        )

    def _sender(self, accounts: ServiceAccounts) -> MailSender:
        match accounts.brevo_api_key.state:
            case SecretState.SAVED:
                return BrevoMailSender(self._brevo_host, accounts.brevo_api_key.value)
            case SecretState.UNREADABLE:
                return UnreadableKeyMailSender()
            case SecretState.MISSING:
                return self._console


class OrganizationMailAccounts(MailAccounts):
    """For the background sender, which works for every organization: a short session for each account, read
    again for each email so that a new key is used at once."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        cipher: SecretCipher,
        factory: MailAccountFactory,
    ):
        self._session_factory = session_factory
        self._cipher = cipher
        self._factory = factory

    async def get_account(self, organization_id: int) -> MailAccount:
        async with self._session_factory() as session:
            enter_organization(session, organization_id)
            organization = await SqlAlchemyOrganizationRepository(session).find_organization_by_id(
                organization_id
            )
            accounts = await SqlAlchemyServiceAccountsRepository(session, self._cipher).get_accounts()
        return self._factory.build(organization, accounts)
