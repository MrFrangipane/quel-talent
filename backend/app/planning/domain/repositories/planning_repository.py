import uuid
from abc import ABC, abstractmethod

from app.planning.domain.models.planning import Mission


class MissionRepository(ABC):
    @abstractmethod
    async def get_all_missions(self, edition_id: int) -> list[Mission]:
        """Missions of an edition with who is on them, in no particular order."""

    @abstractmethod
    async def get_missions_of(self, user_id: uuid.UUID) -> list[Mission]:
        """Missions a member is on, in every edition, with everyone who is on them."""

    @abstractmethod
    async def find_mission_by_id(self, mission_id: int) -> Mission | None:
        """Return a mission with who is on it."""

    @abstractmethod
    async def save_mission(self, mission: Mission) -> Mission:
        """Insert or update a mission. Its assignments are left as they are: see below."""

    @abstractmethod
    async def delete_mission(self, mission_id: int) -> None:
        """Delete a mission and its assignments."""

    # One person at a time, so two organizers working together do not overwrite each other.
    @abstractmethod
    async def add_assignment(self, mission_id: int, user_id: uuid.UUID) -> bool:
        """Put a member on a mission. False when they were already on it."""

    @abstractmethod
    async def set_assignment_note(self, mission_id: int, user_id: uuid.UUID, note: str) -> None:
        """Change the note of a member on a mission."""

    @abstractmethod
    async def remove_assignment(self, mission_id: int, user_id: uuid.UUID) -> None:
        """Take a member off a mission."""
