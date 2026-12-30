from app.identity.application.dto.identity_dto import MeResponse, UpdateMyProfileRequest
from app.identity.application.queries.get_me import GetMeQuery
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.organizations.domain.services.logos import LogoLinks


class UpdateMyProfileCommand:
    def __init__(self, repo: UserRepository, logo_links: LogoLinks):
        self._repo = repo
        self._logo_links = logo_links

    async def execute(self, current_user: User, body: UpdateMyProfileRequest) -> MeResponse:
        current_user.name = body.name.strip()
        current_user.surname = body.surname.strip()
        await self._repo.save_user(current_user)
        return await GetMeQuery(self._repo, self._logo_links).execute(current_user)
