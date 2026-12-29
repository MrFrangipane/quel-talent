from app.planning.application.dto.planning_dto import AssignRequest
from app.planning.domain.models.planning import Volunteer
from app.planning.domain.repositories.planning_repository import VolunteerRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import BusinessRuleViolation


async def find_assignee(
    volunteers: VolunteerRepository, directory: PlanningDirectory, body: AssignRequest
) -> Volunteer:
    """Who to put on a mission or a task. A member or a new name becomes a volunteer."""
    volunteer = await _find_or_create(volunteers, directory, body)
    if volunteer.is_archived:
        raise BusinessRuleViolation(f"{volunteer.name} est archivé·e")
    return volunteer


async def _find_or_create(
    volunteers: VolunteerRepository, directory: PlanningDirectory, body: AssignRequest
) -> Volunteer:
    if body.new_name is not None:
        return await volunteers.save_volunteer(Volunteer(name=body.new_name))
    if body.user_id is not None:
        linked = await volunteers.find_volunteer_by_user(body.user_id)
        if linked:
            return linked
        for member in await directory.get_members():
            if member.user_id == body.user_id:
                return await volunteers.save_volunteer(Volunteer(name=member.name, user_id=member.user_id))
    else:
        volunteer = await volunteers.find_volunteer_by_id(body.volunteer_id)
        if volunteer:
            return volunteer
    raise BusinessRuleViolation("Cette personne n'existe pas")
