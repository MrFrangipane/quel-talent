from app.identity.application.dto.identity_dto import UserResponse, to_user_response
from app.identity.domain.repositories.user_repository import UserRepository


class GetUsersQuery:
    def __init__(self, repo: UserRepository):
        self._repo = repo

    async def execute(self) -> list[UserResponse]:
        return [to_user_response(user) for user in await self._repo.get_all_users()]
