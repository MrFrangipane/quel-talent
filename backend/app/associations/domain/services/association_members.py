import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.associations.domain.models.association import Association


@dataclass(frozen=True)
class AssociationMember:
    """All a superuser sees of the members of an association, to appoint its admins."""

    user_id: uuid.UUID
    name: str
    email: str
    is_admin: bool


class AssociationMembers(ABC):
    """Port onto the identity context, which owns the members. A request only works for one association."""

    @abstractmethod
    async def get_members(self, association: Association) -> list[AssociationMember]:
        """The active members, ordered by name."""

    @abstractmethod
    async def join(self, association: Association, user_id: uuid.UUID) -> None:
        """Make the user a member, without any role; nothing changes when they already are. Raises
        `PermissionDenied` when an admin took their access away."""

    @abstractmethod
    async def appoint_admin(self, association: Association, user_id: uuid.UUID) -> bool:
        """Add the admin role to a member. False when they are not an active member."""


class AssociationDefaults(ABC):
    """What an association needs before anyone uses it."""

    @abstractmethod
    async def create(self, association: Association) -> None:
        """Give a new association its proof states and income types."""
