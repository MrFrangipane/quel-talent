import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.identity.dependencies import get_current_user, get_user_repo, require_permission
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.planning.application.commands.add_template_items import AddTemplateItemsCommand
from app.planning.application.commands.edit_missions import (
    AssignCommand,
    CreateMissionsCommand,
    DeleteMissionCommand,
    SetAssignmentNoteCommand,
    UnassignCommand,
    UpdateMissionCommand,
)
from app.planning.application.dto.event_template_dto import TemplateItemsRequest, TemplateItemsResponse
from app.planning.application.dto.planning_dto import (
    AssignmentNoteRequest,
    AssignRequest,
    MissionPlanRequest,
    MissionRequest,
    MissionResponse,
    MissionSeriesRequest,
    MyMissionsResponse,
    PlanningMemberResponse,
    PlanningResponse,
    TodoCountResponse,
)
from app.planning.application.queries.get_planning import (
    GetMyMissionsQuery,
    GetPlanningMembersQuery,
    GetPlanningQuery,
)
from app.planning.application.queries.get_todo_counts import GetTodoCountsQuery
from app.planning.dependencies import (
    get_mission_repo,
    get_planning_directory,
    get_task_repo,
    get_todo_repo,
)
from app.planning.domain.repositories.planning_repository import MissionRepository
from app.planning.domain.repositories.task_repository import TaskRepository
from app.planning.domain.repositories.todo_repository import TodoRepository
from app.planning.domain.services.planning_directory import PlanningDirectory

planning_router = APIRouter()


# Every member reads the planning. Who may change a mission depends on its department, so the guard of the
# routes that do is only the first check: the commands refuse those who neither manage the planning nor
# lead that department.
Reader = Annotated[User, Depends(require_permission(Permission.READ_EVENTS))]
Missions = Annotated[MissionRepository, Depends(get_mission_repo)]
Tasks = Annotated[TaskRepository, Depends(get_task_repo)]
Directory = Annotated[PlanningDirectory, Depends(get_planning_directory)]


def _manages(user: User) -> bool:
    return user.can(Permission.MANAGE_PLANNING)


# ── Missions ──────────────────────────────────────────────
@planning_router.get("/my-missions", response_model=MyMissionsResponse, operation_id="get_my_missions")
async def get_my_missions(user: Reader, missions: Missions, directory: Directory):
    return await GetMyMissionsQuery(missions, directory).execute(user.id)


@planning_router.get(
    "/my-todo-counts", response_model=list[TodoCountResponse], operation_id="get_my_todo_counts"
)
async def get_my_todo_counts(
    user: Annotated[User, Depends(get_current_user)],  # about all their organizations, not one
    todo: Annotated[TodoRepository, Depends(get_todo_repo)],
    users: Annotated[UserRepository, Depends(get_user_repo)],
):
    return await GetTodoCountsQuery(todo, users).execute(user.id)


@planning_router.get(
    "/editions/{edition_id}/planning", response_model=PlanningResponse, operation_id="get_planning"
)
async def get_planning(edition_id: int, user: Reader, missions: Missions, directory: Directory):
    return await GetPlanningQuery(missions, directory).execute(edition_id, user.id, _manages(user))


@planning_router.post(
    "/editions/{edition_id}/missions",
    response_model=MissionResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mission",
)
async def create_mission(
    edition_id: int, body: MissionRequest, user: Reader, missions: Missions, directory: Directory
):
    return (await _create(edition_id, [body], user, missions, directory))[0]


@planning_router.post(
    "/editions/{edition_id}/missions/series",
    response_model=list[MissionResponse],
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mission_series",
)
async def create_mission_series(
    edition_id: int, body: MissionSeriesRequest, user: Reader, missions: Missions, directory: Directory
):
    return await _create(edition_id, [body], user, missions, directory)


async def _create(
    edition_id: int,
    items: Sequence[MissionRequest],
    user: User,
    missions: MissionRepository,
    directory: PlanningDirectory,
) -> list[MissionResponse]:
    command = CreateMissionsCommand(missions, directory, user.id, _manages(user))
    plans = [MissionPlanRequest(**item.model_dump()) for item in items]
    return await command.execute(edition_id, plans)


@planning_router.put("/missions/{mission_id}", response_model=MissionResponse, operation_id="update_mission")
async def update_mission(
    mission_id: int, body: MissionRequest, user: Reader, missions: Missions, directory: Directory
):
    command = UpdateMissionCommand(missions, directory, user.id, _manages(user))
    return await command.execute(mission_id, body)


@planning_router.delete(
    "/missions/{mission_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_mission"
)
async def delete_mission(mission_id: int, user: Reader, missions: Missions, directory: Directory) -> None:
    await DeleteMissionCommand(missions, directory, user.id, _manages(user)).execute(mission_id)


# ── From a template ───────────────────────────────────────
@planning_router.post(
    "/editions/{edition_id}/template-items",
    response_model=TemplateItemsResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="add_template_items",
)
async def add_template_items(
    edition_id: int,
    body: TemplateItemsRequest,
    user: Reader,
    tasks: Tasks,
    missions: Missions,
    directory: Directory,
):
    command = AddTemplateItemsCommand(tasks, missions, directory, user.id, _manages(user))
    return await command.execute(edition_id, body)


# ── Who is on a mission ───────────────────────────────────
@planning_router.post(
    "/missions/{mission_id}/assignments", response_model=MissionResponse, operation_id="assign_member"
)
async def assign_member(
    mission_id: int,
    body: AssignRequest,
    user: Reader,
    missions: Missions,
    directory: Directory,
):
    command = AssignCommand(missions, directory, user.id, _manages(user))
    return await command.execute(mission_id, body)


@planning_router.put(
    "/missions/{mission_id}/assignments/{user_id}",
    response_model=MissionResponse,
    operation_id="set_assignment_note",
)
async def set_assignment_note(
    mission_id: int,
    user_id: uuid.UUID,
    body: AssignmentNoteRequest,
    user: Reader,
    missions: Missions,
    directory: Directory,
):
    command = SetAssignmentNoteCommand(missions, directory, user.id, _manages(user))
    return await command.execute(mission_id, user_id, body)


@planning_router.delete(
    "/missions/{mission_id}/assignments/{user_id}",
    response_model=MissionResponse,
    operation_id="unassign_member",
)
async def unassign_member(
    mission_id: int, user_id: uuid.UUID, user: Reader, missions: Missions, directory: Directory
):
    command = UnassignCommand(missions, directory, user.id, _manages(user))
    return await command.execute(mission_id, user_id)


# ── Who can be on one ─────────────────────────────────────
@planning_router.get(
    "/planning-members", response_model=list[PlanningMemberResponse], operation_id="get_planning_members"
)
async def get_planning_members(_: Reader, directory: Directory):
    return await GetPlanningMembersQuery(directory).execute()
