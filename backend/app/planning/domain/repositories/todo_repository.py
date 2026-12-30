import datetime
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.planning.domain.models.planning import Mission


@dataclass(frozen=True)
class AssignedMission:
    """A mission a user is on, without the others who are."""

    organization_id: int
    mission: Mission
    edition_date: datetime.date


class TodoRepository(ABC):
    """What a user has to do in all their organizations, not only in that of the request. Never gives anything
    but what they are in charge of themselves."""

    @abstractmethod
    async def count_open_tasks(self, user_id: uuid.UUID, organization_ids: set[int]) -> dict[int, int]:
        """Their tasks left to do, by organization. Those with none are left out."""

    @abstractmethod
    async def get_missions(self, user_id: uuid.UUID, organization_ids: set[int]) -> list[AssignedMission]:
        """Their missions, past ones included, in the editions that are not deleted."""
