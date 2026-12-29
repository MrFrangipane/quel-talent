import datetime
import uuid

from app.planning.application.dto.planning_dto import (
    AssignmentNoteRequest,
    AssignRequest,
    MissionRequest,
    MissionResponse,
    MissionSeriesRequest,
    parse_time,
    to_mission_response,
)
from app.planning.application.planning_rights import planning_editor
from app.planning.domain.models.planning import Mission, PlanningEditor, Volunteer
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.domain.services.planning_directory import PlanningDirectory
from app.shared.domain.errors import AlreadyExists, BusinessRuleViolation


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

    async def _editor(self, occurrence_id: int) -> PlanningEditor:
        return await planning_editor(self._directory, self._user_id, self._manages_planning, occurrence_id)

    async def _find_editable(self, mission_id: int) -> Mission | None:
        mission = await self._missions.find_mission_by_id(mission_id)
        if mission:
            (await self._editor(mission.occurrence_id)).check_can_edit(mission.department_id)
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

    async def _reload(self, mission_id: int) -> MissionResponse:
        return to_mission_response(await self._missions.find_mission_by_id(mission_id))


class CreateMissionCommand(_MissionCommand):
    async def execute(self, occurrence_id: int, body: MissionRequest) -> MissionResponse | None:
        if not await self._directory.occurrence_exists(occurrence_id):
            return None
        (await self._editor(occurrence_id)).check_can_edit(body.department_id)
        mission = Mission(occurrence_id=occurrence_id, title=body.title)
        await self._fill(mission, body)
        return to_mission_response(await self._missions.save_mission(mission))


class CreateMissionSeriesCommand(_MissionCommand):
    async def execute(self, occurrence_id: int, body: MissionSeriesRequest) -> list[MissionResponse] | None:
        if not await self._directory.occurrence_exists(occurrence_id):
            return None
        (await self._editor(occurrence_id)).check_can_edit(body.department_id)
        period = Mission(occurrence_id=occurrence_id, title=body.title)
        await self._fill(period, body)
        shifts = period.split(datetime.timedelta(minutes=body.every_minutes))
        return [to_mission_response(await self._missions.save_mission(shift)) for shift in shifts]


class UpdateMissionCommand(_MissionCommand):
    async def execute(self, mission_id: int, body: MissionRequest) -> MissionResponse | None:
        mission = await self._find_editable(mission_id)
        if mission is None:
            return None
        # A chief cannot give the mission away either: they could not take it back.
        (await self._editor(mission.occurrence_id)).check_can_edit(body.department_id)
        await self._fill(mission, body)
        return to_mission_response(await self._missions.save_mission(mission))


class DeleteMissionCommand(_MissionCommand):
    async def execute(self, mission_id: int) -> bool:
        if await self._find_editable(mission_id) is None:
            return False
        await self._missions.delete_mission(mission_id)
        return True


class AssignCommand(_MissionCommand):
    def __init__(
        self,
        missions: MissionRepository,
        volunteers: VolunteerRepository,
        directory: PlanningDirectory,
        user_id: uuid.UUID,
        manages_planning: bool,
    ):
        super().__init__(missions, directory, user_id, manages_planning)
        self._volunteers = volunteers

    async def execute(self, mission_id: int, body: AssignRequest) -> MissionResponse | None:
        mission = await self._find_editable(mission_id)
        if mission is None:
            return None
        volunteer = await self._volunteer(body)
        if volunteer.is_archived:
            raise BusinessRuleViolation(f"{volunteer.name} est archivé·e")
        is_on_it = mission.assignment_of(volunteer.id) is not None
        if is_on_it or not await self._missions.add_assignment(mission_id, volunteer.id):
            raise AlreadyExists(f"{volunteer.name} est déjà sur cette mission")
        return await self._reload(mission_id)

    async def _volunteer(self, body: AssignRequest) -> Volunteer:
        if body.new_name is not None:
            return await self._volunteers.save_volunteer(Volunteer(name=body.new_name))
        if body.user_id is not None:
            linked = await self._volunteers.find_volunteer_by_user(body.user_id)
            if linked:
                return linked
            for member in await self._directory.get_members():
                if member.user_id == body.user_id:
                    return await self._volunteers.save_volunteer(
                        Volunteer(name=member.name, user_id=member.user_id)
                    )
        else:
            volunteer = await self._volunteers.find_volunteer_by_id(body.volunteer_id)
            if volunteer:
                return volunteer
        raise BusinessRuleViolation("Cette personne n'existe pas")


class SetAssignmentNoteCommand(_MissionCommand):
    async def execute(
        self, mission_id: int, volunteer_id: int, body: AssignmentNoteRequest
    ) -> MissionResponse | None:
        mission = await self._find_editable(mission_id)
        if mission is None or mission.assignment_of(volunteer_id) is None:
            return None
        await self._missions.set_assignment_note(mission_id, volunteer_id, body.note)
        return await self._reload(mission_id)


class UnassignCommand(_MissionCommand):
    async def execute(self, mission_id: int, volunteer_id: int) -> MissionResponse | None:
        """Someone already taken off (by another organizer) is no error."""
        if await self._find_editable(mission_id) is None:
            return None
        await self._missions.remove_assignment(mission_id, volunteer_id)
        return await self._reload(mission_id)
