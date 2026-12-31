import uuid

from app.planning.domain.services.planning_directory import Member, PlanningDirectory
from app.shared.domain.errors import BusinessRuleViolation


async def find_assignee(directory: PlanningDirectory, user_id: uuid.UUID) -> Member:
    """Who to put on a mission or a task: an active member of the organization."""
    for member in await directory.get_members():
        if member.user_id == user_id:
            return member
    raise BusinessRuleViolation("Cette personne n'est pas membre de l'organisation")
