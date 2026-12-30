import uuid

from app.identity.application.dto.identity_dto import UpdateUserRequest, UserResponse, to_user_response
from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class UpdateUserCommand:
    """A member of the organization: their roles and access there. Their name is that of their account."""

    def __init__(self, repo: UserRepository):
        self._repo = repo

    async def execute(self, current_user: User, user_id: uuid.UUID, body: UpdateUserRequest) -> UserResponse:
        user = await self._repo.find_member(user_id)
        if user is None:
            raise NotFound("User not found")
        if user.id == current_user.id and (Role.ADMIN not in body.roles or not body.is_active):
            raise BusinessRuleViolation("Vous ne pouvez pas retirer votre propre accès administrateur")

        user.name = body.name.strip()
        user.surname = body.surname.strip()
        user.roles = set(body.roles)
        user.is_active = body.is_active
        await self._repo.save_member(user)
        return to_user_response(user)
