from abc import ABC, abstractmethod

from app.erasure.domain.models.organization_files import OrganizationFiles


class OrganizationData(ABC):
    """Everything an organization holds, whatever the context it belongs to."""

    @abstractmethod
    async def enter(self, organization_id: int) -> None:
        """From now on, only this organization; nobody else erases it until the end of the transaction. To
        call before reading it, so that what is read is still true when it is erased."""

    @abstractmethod
    async def list_files(self) -> OrganizationFiles:
        """The files its rows point to."""

    @abstractmethod
    async def empty_sandbox(self) -> None:
        """Delete every row, except its members and its accounts on other services. Refused for any
        organization that is not a sandbox."""

    @abstractmethod
    async def delete_organization(self) -> None:
        """Delete every row, and the organization. The accounts of its members stay, as they may be in others.
        Refused while a real organization is active."""

    @abstractmethod
    async def without_used(self, files: OrganizationFiles) -> OrganizationFiles:
        """Those no row points to, of any organization."""


class FileRemover(ABC):
    @abstractmethod
    async def delete(self, files: OrganizationFiles) -> None:
        """Those already gone are ignored."""
