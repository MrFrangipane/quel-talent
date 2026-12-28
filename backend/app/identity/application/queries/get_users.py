from app.identity.application.dto.identity_dto import UserNameResponse, UserResponse, to_user_response
from app.identity.domain.repositories.user_repository import UserRepository


class GetUsersQuery:
    def __init__(self, repo: UserRepository):
        self._repo = repo

    async def execute(self) -> list[UserResponse]:
        return [to_user_response(user) for user in await self._repo.get_all_users()]


class GetUserNamesQuery:
    def __init__(self, repo: UserRepository):
        self._repo = repo

    async def execute(self) -> list[UserNameResponse]:
        return [
            UserNameResponse(id=user.id, full_name=user.full_name)
            for user in await self._repo.get_all_users()
        ]
