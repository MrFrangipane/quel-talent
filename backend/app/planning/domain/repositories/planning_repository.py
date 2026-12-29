import uuid
from abc import ABC, abstractmethod

from app.planning.domain.models.planning import Mission, Volunteer


class VolunteerRepository(ABC):
    @abstractmethod
    async def get_all_volunteers(self) -> list[Volunteer]:
        """Every volunteer, archived ones included, ordered by name."""

    @abstractmethod
    async def find_volunteer_by_id(self, volunteer_id: int) -> Volunteer | None:
        """Return a volunteer by id."""

    @abstractmethod
    async def find_volunteer_by_user(self, user_id: uuid.UUID) -> Volunteer | None:
        """Return the volunteer an account is linked to."""

    @abstractmethod
    async def save_volunteer(self, volunteer: Volunteer) -> Volunteer:
        """Insert or update a volunteer."""


class MissionRepository(ABC):
    @abstractmethod
    async def get_all_missions(self, occurrence_id: int) -> list[Mission]:
        """Missions of an occurrence with who is on them, in no particular order."""

    @abstractmethod
    async def get_missions_of(self, volunteer_id: int) -> list[Mission]:
        """Missions a volunteer is on, in every occurrence, with everyone who is on them."""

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
    async def add_assignment(self, mission_id: int, volunteer_id: int) -> bool:
        """Put a volunteer on a mission. False when they were already on it."""

    @abstractmethod
    async def set_assignment_note(self, mission_id: int, volunteer_id: int, note: str) -> None:
        """Change the note of a volunteer on a mission."""

    @abstractmethod
    async def remove_assignment(self, mission_id: int, volunteer_id: int) -> None:
        """Take a volunteer off a mission."""
