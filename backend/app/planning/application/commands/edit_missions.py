import datetime
import uuid

from app.planning.application.assignees import find_assignee
from app.planning.application.dto.planning_dto import (
    AssignmentNoteRequest,
    AssignRequest,
    MissionPlanRequest,
    MissionRequest,
    MissionResponse,
    parse_time,
    to_mission_response,
)
from app.planning.application.planning_rights import planning_editor
from app.planning.domain.models.planning import Mission, PlanningEditor
from app.planning.domain.repositories.planning_repository import MissionRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation, NotFound


class _MissionCommand:
    """`user_id` and `manages_planning` say who is asking: a department chief only edits their own."""

    def __init__(
        self,
        missions: MissionRepository,
        directory: PlanningDirectory,
        user_id: uuid.UUID,
        manages_planning: bool,
    ):
        self._missions = missions
        self._directory = directory
        self._user_id = user_id
        self._manages_planning = manages_planning

    async def _editor(self, edition_id: int) -> PlanningEditor:
        return await planning_editor(self._directory, self._user_id, self._manages_planning, edition_id)

    async def _get_editable(self, mission_id: int) -> Mission:
        mission = await self._missions.find_mission_by_id(mission_id)
        if mission is None:
            raise NotFound("Mission not found")
        (await self._editor(mission.edition_id)).check_can_edit(mission.department_id)
        return mission

    async def _fill(self, mission: Mission, body: MissionRequest) -> None:
        if body.department_id is not None and not await self._directory.department_exists(body.department_id):
            raise BusinessRuleViolation("Ce pôle n'existe pas")
        mission.title = body.title
        mission.department_id = body.department_id
        mission.day = body.day
        mission.start = parse_time(body.start)
        mission.end = parse_time(body.end)
        mission.place = body.place
        mission.people_needed = body.people_needed
        mission.note = body.note
        mission.check()

    async def _to_response(self, mission: Mission) -> MissionResponse:
        return to_mission_response(mission, await self._directory.get_user_names())

    async def _reload(self, mission_id: int) -> MissionResponse:
        return await self._to_response(await self._missions.find_mission_by_id(mission_id))


class CreateMissionsCommand(_MissionCommand):
    """The missions that are asked for; those with `every_minutes` are cut into shifts."""

    async def execute(self, edition_id: int, items: list[MissionPlanRequest]) -> list[MissionResponse]:
        if not await self._directory.edition_exists(edition_id):
            raise NotFound("Edition not found")
        editor = await self._editor(edition_id)
        for item in items:
            editor.check_can_edit(item.department_id)
        created = []
        for item in items:
            mission = Mission(edition_id=edition_id, title=item.title)
            await self._fill(mission, item)
            if item.every_minutes is None:
                shifts = [mission]
            else:
                shifts = mission.split(datetime.timedelta(minutes=item.every_minutes))
            for shift in shifts:
                saved = await self._missions.save_mission(shift)
                created.append(to_mission_response(saved, {}))  # nobody is on it yet
        return created


class UpdateMissionCommand(_MissionCommand):
    async def execute(self, mission_id: int, body: MissionRequest) -> MissionResponse:
        mission = await self._get_editable(mission_id)
        # A chief cannot give the mission away either: they could not take it back.
        (await self._editor(mission.edition_id)).check_can_edit(body.department_id)
        await self._fill(mission, body)
        return await self._to_response(await self._missions.save_mission(mission))


class DeleteMissionCommand(_MissionCommand):
    async def execute(self, mission_id: int) -> None:
        await self._get_editable(mission_id)
        await self._missions.delete_mission(mission_id)


class AssignCommand(_MissionCommand):
    async def execute(self, mission_id: int, body: AssignRequest) -> MissionResponse:
        mission = await self._get_editable(mission_id)
        member = await find_assignee(self._directory, body.user_id)
        is_on_it = mission.assignment_of(member.user_id) is not None
        if is_on_it or not await self._missions.add_assignment(mission_id, member.user_id):
            raise AlreadyExists(f"{member.name} est déjà sur cette mission")
        return await self._reload(mission_id)


class SetAssignmentNoteCommand(_MissionCommand):
    async def execute(
        self, mission_id: int, user_id: uuid.UUID, body: AssignmentNoteRequest
    ) -> MissionResponse:
        mission = await self._get_editable(mission_id)
        if mission.assignment_of(user_id) is None:
            raise NotFound("Assignment not found")
        await self._missions.set_assignment_note(mission_id, user_id, body.note)
        return await self._reload(mission_id)


class UnassignCommand(_MissionCommand):
    async def execute(self, mission_id: int, user_id: uuid.UUID) -> MissionResponse:
        """Someone already taken off (by another organizer) is no error."""
        await self._get_editable(mission_id)
        await self._missions.remove_assignment(mission_id, user_id)
        return await self._reload(mission_id)
