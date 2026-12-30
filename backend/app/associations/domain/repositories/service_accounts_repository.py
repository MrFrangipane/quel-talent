from abc import ABC, abstractmethod

from app.associations.domain.models.service_accounts import ServiceAccounts


class ServiceAccountsRepository(ABC):
    """The accounts of the association of the request. Secrets are encrypted in the database."""

    @abstractmethod
    async def get_accounts(self) -> ServiceAccounts:
        """Empty ones until an admin saves them."""

    @abstractmethod
    async def save_accounts(self, accounts: ServiceAccounts) -> None:
        """Insert or update. An unreadable secret stays as it is."""
