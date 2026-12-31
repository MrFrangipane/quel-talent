from pydantic import BaseModel, Field

from app.organizations.domain.models.organization import Organization
from app.organizations.domain.services.logos import LogoLinks


# ── Inbound ───────────────────────────────────────────────
class ColorRequest(BaseModel):
    color: str = Field(pattern=r"^(#[0-9a-fA-F]{6})?$")  # empty: the app's own


# ── Outbound ──────────────────────────────────────────────
class BrandingResponse(BaseModel):
    """How the pages and emails of an organization look."""

    name: str
    color: str  # empty: the app's own
    logo_url: str
    has_own_logo: bool


def to_branding_response(organization: Organization, links: LogoLinks) -> BrandingResponse:
    return BrandingResponse(
        name=organization.name,
        color=organization.color,
        logo_url=links.url(organization.logo_token),
        has_own_logo=bool(organization.logo_token),
    )


class PublicOrganizationResponse(BaseModel):
    """What the pages without an account show of the organization they are about."""

    name: str
    color: str  # empty: the app's own
    logo_url: str
    is_sandbox: bool


def to_public_organization_response(
    organization: Organization, links: LogoLinks
) -> PublicOrganizationResponse:
    return PublicOrganizationResponse(
        name=organization.name,
        color=organization.color,
        logo_url=links.url(organization.logo_token),
        is_sandbox=organization.is_sandbox,
    )
