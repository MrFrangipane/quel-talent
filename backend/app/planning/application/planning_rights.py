import uuid

from app.planning.domain.models.planning import PlanningEditor
from app.planning.domain.services.planning_directory import PlanningDirectory


async def planning_editor(
    directory: PlanningDirectory, user_id: uuid.UUID, manages_planning: bool, occurrence_id: int
) -> PlanningEditor:
    """Whoever manages the planning edits all of it; the others, the departments they lead in this edition."""
    if manages_planning:
        return PlanningEditor(edits_all=True)
    return PlanningEditor(department_ids=await directory.departments_led_by(user_id, occurrence_id))
