from app.finance.application.actor import Actor
from app.identity.domain.models.user import Role, User


def actor_of(user: User) -> Actor:
    return Actor(user_id=user.id, is_manager=user.has_any_role(Role.ACCOUNTANT))


def image_media_type(content: bytes) -> str:
    return "image/png" if content.startswith(b"\x89PNG") else "image/jpeg"


IMAGE_RESPONSES = {200: {"content": {"image/jpeg": {}, "image/png": {}}}}
