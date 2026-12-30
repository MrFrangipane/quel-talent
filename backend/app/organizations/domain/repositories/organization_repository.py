from abc import ABC, abstractmethod

from app.organizations.domain.models.organization import Organization


class OrganizationRepository(ABC):
    @abstractmethod
    async def get_all_organizations(self) -> list[Organization]:
        """Every organization, inactive ones included, ordered by name."""

    @abstractmethod
    async def find_organization_by_id(self, organization_id: int) -> Organization | None:
        """Return an organization by id."""

    @abstractmethod
    async def find_organization_by_slug(self, slug: str) -> Organization | None:
        """Return the organization whose pages are under `/a/<slug>`."""

    @abstractmethod
    async def find_organization_by_join_secret(self, secret: str) -> Organization | None:
        """Return the organization a join link is for."""

    @abstractmethod
    async def save_organization(self, organization: Organization) -> Organization:
        """Insert or update an organization."""
