import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Member:
    """An account of the organization that can be put on missions."""

    user_id: uuid.UUID
    name: str


class PlanningDirectory(ABC):
    """What the planning needs from the events, departments and identity contexts."""

    @abstractmethod
    async def edition_exists(self, edition_id: int) -> bool:
        """Whether there is such an edition."""

    @abstractmethod
    async def get_edition_ids(self) -> set[int]:
        """The editions that are not deleted."""

    @abstractmethod
    async def department_exists(self, department_id: int) -> bool:
        """Whether there is such a department."""

    @abstractmethod
    async def departments_led_by(self, user_id: uuid.UUID, edition_id: int) -> frozenset[int]:
        """Departments the user is the chief or a deputy of, for this edition."""

    @abstractmethod
    async def get_members(self) -> list[Member]:
        """Active accounts with a role and a name, ordered by name."""

    @abstractmethod
    async def get_user_names(self) -> dict[uuid.UUID, str]:
        """The name of every account, inactive ones included."""
