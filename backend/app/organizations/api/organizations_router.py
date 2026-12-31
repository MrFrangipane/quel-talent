import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.identity.dependencies import (
    get_current_organization,
    get_current_user,
    require_permission,
    require_superuser,
)
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.organizations.application.commands.join_organization import (
    GetJoinPreviewQuery,
    JoinOrganizationCommand,
    ReplaceJoinLinkCommand,
)
from app.organizations.application.commands.manage_organizations import (
    AppointAdminCommand,
    CreateOrganizationCommand,
    UpdateOrganizationCommand,
)
from app.organizations.application.commands.save_branding import (
    RemoveLogoCommand,
    SaveColorCommand,
    SaveLogoCommand,
    SaveLogoOfCommand,
)
from app.organizations.application.commands.save_service_accounts import (
    GetServiceAccountsQuery,
    SaveServiceAccountsCommand,
)
from app.organizations.application.dto.branding_dto import (
    BrandingResponse,
    ColorRequest,
    PublicOrganizationResponse,
    to_branding_response,
)
from app.organizations.application.dto.organizations_dto import (
    CreateOrganizationRequest,
    JoinedOrganizationResponse,
    JoinLinkResponse,
    OrganizationMemberResponse,
    OrganizationResponse,
    UpdateOrganizationRequest,
)
from app.organizations.application.dto.service_accounts_dto import (
    ServiceAccountsRequest,
    ServiceAccountsResponse,
)
from app.organizations.application.queries.get_organizations import (
    GetOrganizationMembersQuery,
    GetOrganizationsQuery,
)
from app.organizations.dependencies import (
    get_logo_links,
    get_logo_preparer,
    get_logo_storage,
    get_organization_repo,
    get_service_accounts_repo,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.organizations.domain.services.logos import LogoLinks, LogoPreparer, LogoStorage
from app.organizations.domain.services.organization_members import OrganizationDefaults, OrganizationMembers
from app.organizations.infrastructure.gateways.finance_organization_defaults import (
    FinanceOrganizationDefaults,
)
from app.organizations.infrastructure.gateways.identity_organization_members import (
    IdentityOrganizationMembers,
)
from app.shared.dependencies import get_client_key, get_db_session, get_rate_limiter
from app.shared.domain.errors import NotFound
from app.shared.domain.services.rate_limiter import RateLimiter

organizations_router = APIRouter()  # superusers
organization_router = APIRouter()  # the admins of the organization of the request
join_router = APIRouter()  # whoever has the link
public_logos_router = APIRouter()  # no account: shown in emails and public pages


# Built here: `app.identity.dependencies` already imports `app.organizations.dependencies`.
async def get_organization_members(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrganizationMembers:
    return IdentityOrganizationMembers(session)


async def get_organization_defaults(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OrganizationDefaults:
    return FinanceOrganizationDefaults(session)


Superuser = Annotated[User, Depends(require_superuser)]
OrganizationManager = Annotated[User, Depends(require_permission(Permission.MANAGE_ORGANIZATION))]
CurrentOrganization = Annotated[Organization, Depends(get_current_organization)]
Repo = Annotated[OrganizationRepository, Depends(get_organization_repo)]
Accounts = Annotated[ServiceAccountsRepository, Depends(get_service_accounts_repo)]
Members = Annotated[OrganizationMembers, Depends(get_organization_members)]
Defaults = Annotated[OrganizationDefaults, Depends(get_organization_defaults)]
Links = Annotated[LogoLinks, Depends(get_logo_links)]
Logos = Annotated[LogoStorage, Depends(get_logo_storage)]
Preparer = Annotated[LogoPreparer, Depends(get_logo_preparer)]
RateLimit = Annotated[RateLimiter, Depends(get_rate_limiter)]
ClientKey = Annotated[str, Depends(get_client_key)]


# ── Superusers ────────────────────────────────────────────
@organizations_router.get(
    "/admin/organizations", response_model=list[OrganizationResponse], operation_id="get_organizations"
)
async def get_organizations(_: Superuser, repo: Repo):
    return await GetOrganizationsQuery(repo).execute()


@organizations_router.post(
    "/admin/organizations",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_organization",
)
async def create_organization(body: CreateOrganizationRequest, _: Superuser, repo: Repo, defaults: Defaults):
    return await CreateOrganizationCommand(repo, defaults).execute(body)


@organizations_router.put(
    "/admin/organizations/{organization_id}",
    response_model=OrganizationResponse,
    operation_id="update_organization",
)
async def update_organization(
    organization_id: int, body: UpdateOrganizationRequest, _: Superuser, repo: Repo
):
    return await UpdateOrganizationCommand(repo).execute(organization_id, body)


@organizations_router.put(
    "/admin/organizations/{organization_id}/logo",
    response_model=BrandingResponse,
    operation_id="save_logo_of_organization",
)
async def save_logo_of(
    organization_id: int,
    file: Annotated[UploadFile, File()],
    _: Superuser,
    repo: Repo,
    preparer: Preparer,
    storage: Logos,
    links: Links,
):
    content = await file.read(settings.max_upload_size_bytes + 1)
    save_logo = SaveLogoCommand(repo, preparer, storage, links, settings.max_upload_size_bytes)
    return await SaveLogoOfCommand(repo, save_logo).execute(organization_id, content)


@organizations_router.get(
    "/admin/organizations/{organization_id}/members",
    response_model=list[OrganizationMemberResponse],
    operation_id="get_organization_members",
)
async def get_members(organization_id: int, _: Superuser, repo: Repo, members: Members):
    """Names and emails only, to appoint admins."""
    return await GetOrganizationMembersQuery(repo, members).execute(organization_id)


@organizations_router.put(
    "/admin/organizations/{organization_id}/admins/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="appoint_organization_admin",
)
async def appoint_admin(organization_id: int, user_id: uuid.UUID, _: Superuser, repo: Repo, members: Members):
    await AppointAdminCommand(repo, members).execute(organization_id, user_id)


# ── Admins of the organization ─────────────────────────────
@organization_router.get(
    "/organization/join-link", response_model=JoinLinkResponse, operation_id="get_join_link"
)
async def get_join_link(_: OrganizationManager, organization: CurrentOrganization):
    return JoinLinkResponse(secret=organization.join_secret)


@organization_router.post(
    "/organization/join-link/replace", response_model=JoinLinkResponse, operation_id="replace_join_link"
)
async def replace_join_link(_: OrganizationManager, organization: CurrentOrganization, repo: Repo):
    return await ReplaceJoinLinkCommand(repo).execute(organization)


@organization_router.get(
    "/organization/service-accounts",
    response_model=ServiceAccountsResponse,
    operation_id="get_service_accounts",
)
async def get_service_accounts(_: OrganizationManager, repo: Accounts):
    return await GetServiceAccountsQuery(repo).execute()


@organization_router.put(
    "/organization/service-accounts",
    response_model=ServiceAccountsResponse,
    operation_id="save_service_accounts",
)
async def save_service_accounts(
    body: ServiceAccountsRequest, _: OrganizationManager, organization: CurrentOrganization, repo: Accounts
):
    return await SaveServiceAccountsCommand(repo).execute(organization, body)


@organization_router.get(
    "/organization/branding", response_model=BrandingResponse, operation_id="get_branding"
)
async def get_branding(_: OrganizationManager, organization: CurrentOrganization, links: Links):
    return to_branding_response(organization, links)


@organization_router.put(
    "/organization/branding/color", response_model=BrandingResponse, operation_id="save_organization_color"
)
async def save_color(
    body: ColorRequest, _: OrganizationManager, organization: CurrentOrganization, repo: Repo, links: Links
):
    return await SaveColorCommand(repo, links).execute(organization, body)


@organization_router.put(
    "/organization/branding/logo", response_model=BrandingResponse, operation_id="save_organization_logo"
)
async def save_logo(
    file: Annotated[UploadFile, File()],
    _: OrganizationManager,
    organization: CurrentOrganization,
    repo: Repo,
    preparer: Preparer,
    storage: Logos,
    links: Links,
):
    content = await file.read(settings.max_upload_size_bytes + 1)
    command = SaveLogoCommand(repo, preparer, storage, links, settings.max_upload_size_bytes)
    return await command.execute(organization, content)


@organization_router.delete(
    "/organization/branding/logo", response_model=BrandingResponse, operation_id="remove_organization_logo"
)
async def remove_logo(_: OrganizationManager, organization: CurrentOrganization, repo: Repo, links: Links):
    return await RemoveLogoCommand(repo, links).execute(organization)


@public_logos_router.get(
    "/public/logos/{token}",
    response_class=Response,
    operation_id="get_public_logo",
    include_in_schema=False,  # opened by browsers and mail apps
)
async def get_public_logo(token: str, storage: Logos):
    content = await storage.read(token)
    if content is None:
        raise NotFound("Logo not found")
    return Response(
        content=content,
        media_type="image/png",
        headers={
            "Cache-Control": "public, max-age=2592000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ── Join link ─────────────────────────────────────────────
@join_router.get("/join/{secret}", response_model=PublicOrganizationResponse, operation_id="get_join_preview")
async def get_join_preview(secret: str, client: ClientKey, repo: Repo, rate_limiter: RateLimit, links: Links):
    return await GetJoinPreviewQuery(repo, rate_limiter, links).execute(client, secret)


@join_router.post(
    "/join/{secret}", response_model=JoinedOrganizationResponse, operation_id="join_organization"
)
async def join_organization(
    secret: str,
    user: Annotated[User, Depends(get_current_user)],
    client: ClientKey,
    repo: Repo,
    members: Members,
    rate_limiter: RateLimit,
):
    return await JoinOrganizationCommand(repo, members, rate_limiter).execute(client, secret, user.id)
