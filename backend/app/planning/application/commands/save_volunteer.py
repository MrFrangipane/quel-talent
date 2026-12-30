import uuid

from app.planning.application.dto.planning_dto import (
    VolunteerRequest,
    VolunteerResponse,
    to_volunteer_response,
)
from app.planning.domain.models.planning import Volunteer
from app.planning.domain.repositories.planning_repository import VolunteerRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation, NotFound


class SaveVolunteerCommand:
    """Creates a volunteer, or updates the one with this id."""

    def __init__(self, volunteers: VolunteerRepository, directory: PlanningDirectory):
        self._volunteers = volunteers
        self._directory = directory

    async def execute(self, volunteer_id: int | None, body: VolunteerRequest) -> VolunteerResponse:
        if volunteer_id is None:
            volunteer = Volunteer(name=body.name)
        else:
            volunteer = await self._volunteers.find_volunteer_by_id(volunteer_id)
            if volunteer is None:
                raise NotFound("Volunteer not found")
        # An account since deactivated stays linked as long as it is not changed.
        if body.user_id is not None and body.user_id != volunteer.user_id:
            await self._check_account(body.user_id)
        volunteer.name = body.name
        volunteer.emoji = body.emoji
        volunteer.user_id = body.user_id
        volunteer.is_archived = body.is_archived
        saved = await self._volunteers.save_volunteer(volunteer)
        names = await self._directory.get_user_names()
        return to_volunteer_response(saved, names.get(saved.user_id, ""))

    async def _check_account(self, user_id: uuid.UUID) -> None:
        linked = await self._volunteers.find_volunteer_by_user(user_id)
        if linked:
            raise AlreadyExists(f"Ce compte est déjà relié à {linked.name}")
        if user_id not in {member.user_id for member in await self._directory.get_members()}:
            raise BusinessRuleViolation("Ce compte ne peut pas être relié à un bénévole")
