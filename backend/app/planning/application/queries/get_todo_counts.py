import uuid
from collections import Counter

from app.identity.domain.models.permission import Permission
from app.identity.domain.repositories.user_repository import UserRepository
from app.planning.application.dto.planning_dto import TodoCountResponse
from app.planning.domain.repositories.todo_repository import TodoRepository
from app.shared.domain.clock import to_french_time, utc_now


class GetTodoCountsQuery:
    """How much « À faire » holds in each organization of the user, wherever they are now. Only numbers: what
    it is about is read in the organization itself."""

    def __init__(self, todo: TodoRepository, users: UserRepository):
        self._todo = todo
        self._users = users

    async def execute(self, user_id: uuid.UUID) -> list[TodoCountResponse]:
        slugs = {
            membership.organization.id: membership.organization.slug
            for membership in await self._users.get_memberships(user_id)
            if membership.is_open and Permission.READ_EVENTS in membership.permissions
        }
        if not slugs:
            return []
        now = to_french_time(utc_now()).replace(tzinfo=None)
        counts = Counter(await self._todo.count_open_tasks(user_id, set(slugs)))
        counts.update(
            item.organization_id
            for item in await self._todo.get_missions(user_id, set(slugs))
            if not item.mission.is_over(item.edition_date, now)
        )
        return [TodoCountResponse(slug=slug, count=counts[id_]) for id_, slug in slugs.items()]
