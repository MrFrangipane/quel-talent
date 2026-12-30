import uuid

from pydantic import BaseModel, Field

from app.associations.domain.models.association import MAX_SLUG_LENGTH, SLUG_PATTERN, Association
from app.associations.domain.services.association_members import AssociationMember


# ── Inbound ───────────────────────────────────────────────
class CreateAssociationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=2, max_length=MAX_SLUG_LENGTH, pattern=SLUG_PATTERN)


class UpdateAssociationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    is_active: bool


# ── Outbound ──────────────────────────────────────────────
class AssociationResponse(BaseModel):
    """For superusers."""

    id: int
    name: str
    slug: str
    is_active: bool
    join_secret: str


class AssociationMemberResponse(BaseModel):
    """All a superuser sees of the members."""

    id: uuid.UUID
    name: str
    email: str
    is_admin: bool


class JoinLinkResponse(BaseModel):
    secret: str  # the link is `/join/<secret>`


class JoinedAssociationResponse(BaseModel):
    slug: str


def to_association_response(association: Association) -> AssociationResponse:
    return AssociationResponse(
        id=association.id,
        name=association.name,
        slug=association.slug,
        is_active=association.is_active,
        join_secret=association.join_secret,
    )


def to_member_response(member: AssociationMember) -> AssociationMemberResponse:
    return AssociationMemberResponse(
        id=member.user_id, name=member.name, email=member.email, is_admin=member.is_admin
    )
