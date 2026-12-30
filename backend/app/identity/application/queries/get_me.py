from app.identity.application.dto.identity_dto import MeResponse, to_me_response
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.organizations.domain.services.logos import LogoLinks


class GetMeQuery:
    """The account, with what it may do in each of its organizations."""

    def __init__(self, repo: UserRepository, logo_links: LogoLinks):
        self._repo = repo
        self._logo_links = logo_links

    async def execute(self, user: User) -> MeResponse:
        memberships = await self._repo.get_memberships(user.id)
        return to_me_response(
            user, [membership for membership in memberships if membership.is_open], self._logo_links
        )
