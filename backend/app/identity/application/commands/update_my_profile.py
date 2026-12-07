from app.identity.application.dto.identity_dto import UpdateMyProfileRequest, UserResponse, to_user_response
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository


class UpdateMyProfileCommand:
    def __init__(self, repo: UserRepository):
        self._repo = repo

    async def execute(self, current_user: User, body: UpdateMyProfileRequest) -> UserResponse:
        current_user.name = body.name.strip()
        current_user.surname = body.surname.strip()
        return to_user_response(await self._repo.save_user(current_user))
