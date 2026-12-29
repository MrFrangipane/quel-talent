from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.dependencies import require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.planning.application.commands.edit_missions import (
    AssignCommand,
    CreateMissionsCommand,
    DeleteMissionCommand,
    SetAssignmentNoteCommand,
    UnassignCommand,
    UpdateMissionCommand,
)
from app.planning.application.commands.edit_tasks import CreateTasksCommand
from app.planning.application.commands.save_volunteer import SaveVolunteerCommand
from app.planning.application.dto.event_template_dto import TemplateItemsRequest, TemplateItemsResponse
from app.planning.application.dto.planning_dto import (
    AssignmentNoteRequest,
    AssignRequest,
    MissionPlanRequest,
    MissionRequest,
    MissionResponse,
    MissionSeriesRequest,
    MyMissionsResponse,
    PlanningResponse,
    VolunteerPoolResponse,
    VolunteerRequest,
    VolunteerResponse,
)
from app.planning.application.queries.get_planning import (
    GetMyMissionsQuery,
    GetPlanningQuery,
    GetVolunteersQuery,
)
from app.planning.dependencies import (
    get_mission_repo,
    get_planning_directory,
    get_task_repo,
    get_volunteer_repo,
)
from app.planning.domain.repositories.planning_repository import MissionRepository, VolunteerRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.services.planning_directory import PlanningDirectory

planning_router = APIRouter()
volunteers_router = APIRouter()

_OCCURRENCE_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Occurrence not found")
_MISSION_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mission not found")
_VOLUNTEER_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found")

# Every member reads the planning. Who may change a mission depends on its department, so the guard of the
# routes that do is only the first check: the commands refuse those who neither manage the planning nor
# lead that department.
Reader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
Manager = Annotated[User, Depends(require_permission(Permission.MANAGE_PLANNING))]
Missions = Annotated[MissionRepository, Depends(get_mission_repo)]
Tasks = Annotated[TaskRepository, Depends(get_task_repo)]
Volunteers = Annotated[VolunteerRepository, Depends(get_volunteer_repo)]
Directory = Annotated[PlanningDirectory, Depends(get_planning_directory)]


def _manages(user: User) -> bool:
    return user.can(Permission.MANAGE_PLANNING)


# ── Missions ──────────────────────────────────────────────
@planning_router.get("/my-missions", response_model=MyMissionsResponse, operation_id="get_my_missions")
async def get_my_missions(user: Reader, missions: Missions, volunteers: Volunteers, directory: Directory):
    return await GetMyMissionsQuery(missions, volunteers, directory).execute(user.id)


@planning_router.get(
    "/occurrences/{occurrence_id}/planning", response_model=PlanningResponse, operation_id="get_planning"
)
async def get_planning(occurrence_id: int, user: Reader, missions: Missions, directory: Directory):
    result = await GetPlanningQuery(missions, directory).execute(occurrence_id, user.id, _manages(user))
    if result is None:
        raise _OCCURRENCE_NOT_FOUND
    return result


@planning_router.post(
    "/occurrences/{occurrence_id}/missions",
    response_model=MissionResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mission",
)
async def create_mission(
    occurrence_id: int, body: MissionRequest, user: Reader, missions: Missions, directory: Directory
):
    return (await _create(occurrence_id, [body], user, missions, directory))[0]


@planning_router.post(
    "/occurrences/{occurrence_id}/missions/series",
    response_model=list[MissionResponse],
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mission_series",
)
async def create_mission_series(
    occurrence_id: int, body: MissionSeriesRequest, user: Reader, missions: Missions, directory: Directory
):
    return await _create(occurrence_id, [body], user, missions, directory)


async def _create(
    occurrence_id: int,
    items: Sequence[MissionRequest],
    user: User,
    missions: MissionRepository,
    directory: PlanningDirectory,
) -> list[MissionResponse]:
    command = CreateMissionsCommand(missions, directory, user.id, _manages(user))
    plans = [MissionPlanRequest(**item.model_dump()) for item in items]
    result = await command.execute(occurrence_id, plans)
    if result is None:
        raise _OCCURRENCE_NOT_FOUND
    return result


@planning_router.put("/missions/{mission_id}", response_model=MissionResponse, operation_id="update_mission")
async def update_mission(
    mission_id: int, body: MissionRequest, user: Reader, missions: Missions, directory: Directory
):
    command = UpdateMissionCommand(missions, directory, user.id, _manages(user))
    result = await command.execute(mission_id, body)
    if result is None:
        raise _MISSION_NOT_FOUND
    return result


@planning_router.delete(
    "/missions/{mission_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_mission"
)
async def delete_mission(mission_id: int, user: Reader, missions: Missions, directory: Directory) -> None:
    if not await DeleteMissionCommand(missions, directory, user.id, _manages(user)).execute(mission_id):
        raise _MISSION_NOT_FOUND


# ── From a template ───────────────────────────────────────
@planning_router.post(
    "/occurrences/{occurrence_id}/template-items",
    response_model=TemplateItemsResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="add_template_items",
)
async def add_template_items(
    occurrence_id: int,
    body: TemplateItemsRequest,
    user: Reader,
    tasks: Tasks,
    missions: Missions,
    directory: Directory,
):
    create_tasks = CreateTasksCommand(tasks, directory, user.id, _manages(user))
    created_tasks = await create_tasks.execute(occurrence_id, body.tasks)
    if created_tasks is None:
        raise _OCCURRENCE_NOT_FOUND
    # Same transaction: a mission that is refused takes the tasks back too.
    created_missions = await _create(occurrence_id, body.missions, user, missions, directory)
    return TemplateItemsResponse(tasks=created_tasks, missions=created_missions)


# ── Who is on a mission ───────────────────────────────────
@planning_router.post(
    "/missions/{mission_id}/assignments", response_model=MissionResponse, operation_id="assign_volunteer"
)
async def assign_volunteer(
    mission_id: int,
    body: AssignRequest,
    user: Reader,
    missions: Missions,
    volunteers: Volunteers,
    directory: Directory,
):
    command = AssignCommand(missions, volunteers, directory, user.id, _manages(user))
    result = await command.execute(mission_id, body)
    if result is None:
        raise _MISSION_NOT_FOUND
    return result


@planning_router.put(
    "/missions/{mission_id}/assignments/{volunteer_id}",
    response_model=MissionResponse,
    operation_id="set_assignment_note",
)
async def set_assignment_note(
    mission_id: int,
    volunteer_id: int,
    body: AssignmentNoteRequest,
    user: Reader,
    missions: Missions,
    directory: Directory,
):
    command = SetAssignmentNoteCommand(missions, directory, user.id, _manages(user))
    result = await command.execute(mission_id, volunteer_id, body)
    if result is None:
        raise _MISSION_NOT_FOUND
    return result


@planning_router.delete(
    "/missions/{mission_id}/assignments/{volunteer_id}",
    response_model=MissionResponse,
    operation_id="unassign_volunteer",
)
async def unassign_volunteer(
    mission_id: int, volunteer_id: int, user: Reader, missions: Missions, directory: Directory
):
    command = UnassignCommand(missions, directory, user.id, _manages(user))
    result = await command.execute(mission_id, volunteer_id)
    if result is None:
        raise _MISSION_NOT_FOUND
    return result


# ── Volunteers ────────────────────────────────────────────
@volunteers_router.get("/volunteers", response_model=VolunteerPoolResponse, operation_id="get_volunteers")
async def get_volunteers(_: Reader, volunteers: Volunteers, directory: Directory):
    return await GetVolunteersQuery(volunteers, directory).execute()


@volunteers_router.post(
    "/volunteers",
    response_model=VolunteerResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_volunteer",
)
async def create_volunteer(body: VolunteerRequest, _: Manager, volunteers: Volunteers, directory: Directory):
    return await SaveVolunteerCommand(volunteers, directory).execute(None, body)


@volunteers_router.put(
    "/volunteers/{volunteer_id}", response_model=VolunteerResponse, operation_id="update_volunteer"
)
async def update_volunteer(
    volunteer_id: int, body: VolunteerRequest, _: Manager, volunteers: Volunteers, directory: Directory
):
    result = await SaveVolunteerCommand(volunteers, directory).execute(volunteer_id, body)
    if result is None:
        raise _VOLUNTEER_NOT_FOUND
    return result
