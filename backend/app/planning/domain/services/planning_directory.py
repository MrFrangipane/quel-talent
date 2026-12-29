import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Member:
    """An account of the association that can be put on missions."""

    user_id: uuid.UUID
    name: str


class PlanningDirectory(ABC):
    """What the planning needs from the events, departments and identity contexts."""

    @abstractmethod
    async def occurrence_exists(self, occurrence_id: int) -> bool:
        """Whether there is such an occurrence."""

    @abstractmethod
    async def get_occurrence_ids(self) -> set[int]:
        """The occurrences that are not deleted."""

    @abstractmethod
    async def department_exists(self, department_id: int) -> bool:
        """Whether there is such a department."""

    @abstractmethod
    async def departments_led_by(self, user_id: uuid.UUID, occurrence_id: int) -> frozenset[int]:
        """Departments the user is the chief or a deputy of, for this occurrence."""

    @abstractmethod
    async def get_members(self) -> list[Member]:
        """Active accounts with a role and a name, ordered by name."""

    @abstractmethod
    async def get_user_names(self) -> dict[uuid.UUID, str]:
        """The name of every account, inactive ones included."""
