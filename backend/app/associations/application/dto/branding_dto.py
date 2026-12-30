from pydantic import BaseModel, Field

from app.associations.domain.models.association import Association
from app.associations.domain.services.logos import LogoLinks


# ── Inbound ───────────────────────────────────────────────
class ColorRequest(BaseModel):
    color: str = Field(pattern=r"^(#[0-9a-fA-F]{6})?$")  # empty: the app's own


# ── Outbound ──────────────────────────────────────────────
class BrandingResponse(BaseModel):
    """How the pages and emails of an association look."""

    name: str
    color: str  # empty: the app's own
    logo_url: str
    has_own_logo: bool


def to_branding_response(association: Association, links: LogoLinks) -> BrandingResponse:
    return BrandingResponse(
        name=association.name,
        color=association.color,
        logo_url=links.url(association.logo_token),
        has_own_logo=bool(association.logo_token),
    )


class PublicAssociationResponse(BaseModel):
    """What the pages without an account show of the association they are about."""

    name: str
    color: str  # empty: the app's own
    logo_url: str


def to_public_association_response(association: Association, links: LogoLinks) -> PublicAssociationResponse:
    return PublicAssociationResponse(
        name=association.name, color=association.color, logo_url=links.url(association.logo_token)
    )
