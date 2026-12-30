import uuid

from pydantic import BaseModel, Field

from app.associations.domain.services.logos import LogoLinks
from app.identity.domain.models.membership import Membership
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.role import Role
from app.identity.domain.models.user import User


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


class MyAssociationResponse(BaseModel):
    slug: str
    name: str
    color: str  # empty: the app's own
    logo_url: str
    roles: list[Role]
    permissions: list[Permission]  # those the roles give


class MeResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    surname: str
    display_name: str
    is_superuser: bool
    associations: list[MyAssociationResponse]  # those the user can open


class UserResponse(BaseModel):
    """A member of the association."""

    id: uuid.UUID
    email: str
    name: str
    surname: str
    display_name: str
    roles: list[Role]
    permissions: list[Permission]  # those the roles give
    is_active: bool


class UserNameResponse(BaseModel):
    """What every member may know of the others."""

    id: uuid.UUID
    full_name: str  # empty for an imported user who never logged in


class TestEmailResponse(BaseModel):
    recipients: list[str]


def to_me_response(user: User, memberships: list[Membership], logo_links: LogoLinks) -> MeResponse:
    return MeResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        surname=user.surname,
        display_name=user.display_name,
        is_superuser=user.is_superuser,
        associations=[
            MyAssociationResponse(
                slug=membership.association.slug,
                name=membership.association.name,
                color=membership.association.color,
                logo_url=logo_links.url(membership.association.logo_token),
                roles=sorted(membership.roles),
                permissions=sorted(membership.permissions),
            )
            for membership in memberships
        ],
    )


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        surname=user.surname,
        display_name=user.display_name,
        roles=sorted(user.roles),
        permissions=sorted(user.permissions),
        is_active=user.is_active,
    )
