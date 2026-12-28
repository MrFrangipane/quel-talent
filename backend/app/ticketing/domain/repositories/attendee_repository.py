from abc import ABC, abstractmethod

from app.ticketing.domain.models.attendee import AttendeeAssignment, Team


class AttendeeAssignmentRepository(ABC):
    @abstractmethod
    async def get_all_assignments(self, occurrence_id: int) -> list[AttendeeAssignment]:
        """Stored assignments of an occurrence."""

    @abstractmethod
    async def save_assignment(self, assignment: AttendeeAssignment) -> AttendeeAssignment:
        """Upsert on the natural key (attendee_id, occurrence_id)."""

    @abstractmethod
    async def unassign_team(self, team_id: int) -> None:
        """Remove every attendee from a team."""

    @abstractmethod
    async def delete_assignments(self, occurrence_id: int) -> int:
        """Delete every assignment of an occurrence. Returns the number deleted."""


class TeamRepository(ABC):
    @abstractmethod
    async def get_all_teams(self, occurrence_id: int) -> list[Team]:
        """Teams of an occurrence ordered by name."""

    @abstractmethod
    async def find_team_by_id(self, team_id: int) -> Team | None:
        """Return a team by id."""

    @abstractmethod
    async def find_team_by_name(self, occurrence_id: int, name: str) -> Team | None:
        """Return a team by natural key."""

    @abstractmethod
    async def find_teams_by_image(self, url_part: str) -> list[Team]:
        """Teams of any occurrence with an image address that contains this text, ordered by name."""

    @abstractmethod
    async def save_team(self, team: Team) -> Team:
        """Insert or update."""

    @abstractmethod
    async def delete_team(self, team_id: int) -> None:
        """Delete a team."""
