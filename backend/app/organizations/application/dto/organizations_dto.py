import uuid

from pydantic import BaseModel, Field

from app.organizations.domain.models.organization import MAX_SLUG_LENGTH, SLUG_PATTERN, Organization
from app.organizations.domain.services.organization_members import OrganizationMember


# ── Inbound ───────────────────────────────────────────────
class CreateOrganizationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=2, max_length=MAX_SLUG_LENGTH, pattern=SLUG_PATTERN)


class UpdateOrganizationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    is_active: bool


# ── Outbound ──────────────────────────────────────────────
class OrganizationResponse(BaseModel):
    """For superusers."""

    id: int
    name: str
    slug: str
    is_active: bool
    is_sandbox: bool
    join_secret: str


class OrganizationMemberResponse(BaseModel):
    """All a superuser sees of the members."""

    id: uuid.UUID
    name: str
    email: str
    is_admin: bool


class JoinLinkResponse(BaseModel):
    secret: str  # the link is `/join/<secret>`


class JoinedOrganizationResponse(BaseModel):
    slug: str


def to_organization_response(organization: Organization) -> OrganizationResponse:
    return OrganizationResponse(
        id=organization.id,
        name=organization.name,
        slug=organization.slug,
        is_active=organization.is_active,
        is_sandbox=organization.is_sandbox,
        join_secret=organization.join_secret,
    )


def to_member_response(member: OrganizationMember) -> OrganizationMemberResponse:
    return OrganizationMemberResponse(
        id=member.user_id, name=member.name, email=member.email, is_admin=member.is_admin
    )
