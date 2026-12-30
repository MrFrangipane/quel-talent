from abc import ABC, abstractmethod

from app.associations.domain.models.association import Association


class AssociationRepository(ABC):
    @abstractmethod
    async def get_all_associations(self) -> list[Association]:
        """Every association, inactive ones included, ordered by name."""

    @abstractmethod
    async def find_association_by_id(self, association_id: int) -> Association | None:
        """Return an association by id."""

    @abstractmethod
    async def find_association_by_slug(self, slug: str) -> Association | None:
        """Return the association whose pages are under `/a/<slug>`."""

    @abstractmethod
    async def find_association_by_join_secret(self, secret: str) -> Association | None:
        """Return the association a join link is for."""

    @abstractmethod
    async def save_association(self, association: Association) -> Association:
        """Insert or update an association."""
