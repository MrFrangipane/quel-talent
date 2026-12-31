from collections.abc import Callable

from app.organizations.domain.models.service_accounts import SecretState, ServiceAccounts
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.models.ticketing import TicketedEvent, TicketHolder, TicketPayment
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.shared.infrastructure.helloasso.demo_helloasso_catalog import DemoHelloAssoCatalog
from app.shared.infrastructure.helloasso.helloasso_catalog import HelloAssoCatalog
from app.shared.infrastructure.helloasso.helloasso_client import HelloAssoClient
from app.shared.infrastructure.ticketing.sandbox_ticketing_catalog import SandboxTicketingCatalog


class EmptyTicketingCatalog(TicketingCatalog):
    """For an organization without a HelloAsso account."""

    async def list_events(self) -> list[TicketedEvent]:
        return []

    async def list_payments(self, slug: str) -> list[TicketPayment]:
        return []

    async def list_ticket_holders(self, slug: str, order_id: int | None = None) -> list[TicketHolder]:
        return []


class HelloAssoCatalogs:
    """One client, and one cache, per HelloAsso account: what an organization reads never serves another.
    Lives as long as the process; a changed account starts anew."""

    def __init__(self, domain: str, cache_seconds: int, use_demo: bool):
        self._domain = domain
        self._cache_seconds = cache_seconds
        self._without_account = DemoHelloAssoCatalog() if use_demo else EmptyTicketingCatalog()
        self._catalogs: dict[int, tuple[tuple[str, ...], TicketingCatalog]] = {}

    def of(self, organization_id: int, accounts: ServiceAccounts) -> TicketingCatalog:
        if not accounts.uses_helloasso:
            return self._without_account
        if accounts.helloasso_client_secret.state is SecretState.UNREADABLE:
            raise BusinessRuleViolation(
                "Le secret HelloAsso ne peut plus être lu : un administrateur doit le saisir à nouveau"
            )
        account = (
            accounts.helloasso_organization,
            accounts.helloasso_client_id,
            accounts.helloasso_client_secret.value,
        )
        known = self._catalogs.get(organization_id)
        if known is None or known[0] != account:
            organization, client_id, client_secret = account
            client = HelloAssoClient(self._domain, client_id, client_secret, organization)
            known = (account, HelloAssoCatalog(client, self._cache_seconds))
            self._catalogs[organization_id] = known
        return known[1]


class OrganizationTicketingCatalog(TicketingCatalog):
    """The HelloAsso account of the organization of the request, read when first needed: a public link only
    tells which organization it is once opened. Fictional sales for a sandbox."""

    def __init__(
        self,
        organizations: OrganizationRepository,
        accounts: ServiceAccountsRepository,
        catalogs: HelloAssoCatalogs,
        current_organization_id: Callable[[], int],
    ):
        self._organizations = organizations
        self._accounts = accounts
        self._catalogs = catalogs
        self._current_organization_id = current_organization_id
        self._catalog: TicketingCatalog | None = None

    async def _own(self) -> TicketingCatalog:
        if self._catalog is None:
            organization_id = self._current_organization_id()
            organization = await self._organizations.find_organization_by_id(organization_id)
            if organization is not None and organization.sandbox_filled_on is not None:
                self._catalog = SandboxTicketingCatalog(organization.sandbox_filled_on)
            else:
                self._catalog = self._catalogs.of(organization_id, await self._accounts.get_accounts())
        return self._catalog

    async def list_events(self) -> list[TicketedEvent]:
        return await (await self._own()).list_events()

    async def list_payments(self, slug: str) -> list[TicketPayment]:
        return await (await self._own()).list_payments(slug)

    async def list_ticket_holders(self, slug: str, order_id: int | None = None) -> list[TicketHolder]:
        return await (await self._own()).list_ticket_holders(slug, order_id)
