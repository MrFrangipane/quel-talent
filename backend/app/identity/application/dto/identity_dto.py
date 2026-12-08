import uuid

from pydantic import BaseModel, Field

from app.identity.domain.models.user import Role, User


# ── Inbound ───────────────────────────────────────────────
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=255)


class CodeLoginRequest(BaseModel):
    code: str = Field(min_length=1, max_length=2048)


class UpdateMyProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    surname: str = Field(min_length=1, max_length=255)


class UpdateUserRequest(BaseModel):
    name: str = Field(max_length=255)
    surname: str = Field(max_length=255)
    roles: list[Role]
    is_active: bool = True


# ── Outbound ──────────────────────────────────────────────
class AuthorizeUrlResponse(BaseModel):
    url: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    surname: str
    display_name: str
    roles: list[Role]
    is_active: bool


class TestEmailResponse(BaseModel):
    recipients: list[str]


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        surname=user.surname,
        display_name=user.display_name,
        roles=sorted(user.roles),
        is_active=user.is_active,
    )
