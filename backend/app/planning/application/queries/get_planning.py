import uuid

from app.planning.application.dto.planning_dto import (
    MyMissionResponse,
    MyMissionsResponse,
    PlanningResponse,
    VolunteerPoolResponse,
    to_member_response,
    to_mission_response,
    to_volunteer_response,
)
from app.planning.application.planning_rights import planning_editor
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.domain.services.planning_directory import PlanningDirectory


class GetPlanningQuery:
    def __init__(self, missions: MissionRepository, directory: PlanningDirectory):
        self._missions = missions
        self._directory = directory

    async def execute(
        self, occurrence_id: int, user_id: uuid.UUID, manages_planning: bool
    ) -> PlanningResponse | None:
        if not await self._directory.occurrence_exists(occurrence_id):
            return None
        editor = await planning_editor(self._directory, user_id, manages_planning, occurrence_id)
        missions = await self._missions.get_all_missions(occurrence_id)
        return PlanningResponse(
            missions=[to_mission_response(m) for m in sorted(missions, key=lambda m: m.order)],
            can_edit_all=editor.edits_all,
            editable_department_ids=sorted(editor.department_ids),
        )


class GetMyMissionsQuery:
    def __init__(
        self, missions: MissionRepository, volunteers: VolunteerRepository, directory: PlanningDirectory
    ):
        self._missions = missions
        self._volunteers = volunteers
        self._directory = directory

    async def execute(self, user_id: uuid.UUID) -> MyMissionsResponse:
        volunteer = await self._volunteers.find_volunteer_by_user(user_id)
        if volunteer is None:
            return MyMissionsResponse(volunteer_id=None, missions=[])
        occurrence_ids = await self._directory.get_occurrence_ids()
        missions = await self._missions.get_missions_of(volunteer.id)
        return MyMissionsResponse(
            volunteer_id=volunteer.id,
            missions=[
                MyMissionResponse(
                    **to_mission_response(mission).model_dump(), occurrence_id=mission.occurrence_id
                )
                for mission in sorted(missions, key=lambda m: m.order)
                if mission.occurrence_id in occurrence_ids
            ],
        )


class GetVolunteersQuery:
    def __init__(self, volunteers: VolunteerRepository, directory: PlanningDirectory):
        self._volunteers = volunteers
        self._directory = directory

    async def execute(self) -> VolunteerPoolResponse:
        volunteers = await self._volunteers.get_all_volunteers()
        names = await self._directory.get_user_names()
        linked = {volunteer.user_id for volunteer in volunteers}
        return VolunteerPoolResponse(
            volunteers=[to_volunteer_response(v, names.get(v.user_id, "")) for v in volunteers],
            members=[
                to_member_response(member)
                for member in await self._directory.get_members()
                if member.user_id not in linked
            ],
        )
