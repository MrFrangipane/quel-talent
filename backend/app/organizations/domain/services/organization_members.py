import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.organizations.domain.models.organization import Organization


@dataclass(frozen=True)
class OrganizationMember:
    """All a superuser sees of the members of an organization, to appoint its admins."""

    user_id: uuid.UUID
    name: str
    email: str
    is_admin: bool


class OrganizationMembers(ABC):
    """Port onto the identity context, which owns the members. A request only works for one organization."""

    @abstractmethod
    async def get_members(self, organization: Organization) -> list[OrganizationMember]:
        """The active members, ordered by name."""

    @abstractmethod
    async def join(self, organization: Organization, user_id: uuid.UUID) -> None:
        """Make the user a member, without any role, except in a sandbox, where they can try nearly everything
        at once; nothing changes when they already are. Raises `PermissionDenied` when an
        admin took their access away."""

    @abstractmethod
    async def appoint_admin(self, organization: Organization, user_id: uuid.UUID) -> bool:
        """Add the admin role to a member. False when they are not an active member."""


class OrganizationDefaults(ABC):
    """What an organization needs before anyone uses it."""

    @abstractmethod
    async def create(self, organization: Organization) -> None:
        """Give a new organization its proof states and income types."""
