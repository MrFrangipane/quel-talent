import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.application.commands.join_association import (
    GetJoinPreviewQuery,
    JoinAssociationCommand,
    ReplaceJoinLinkCommand,
)
from app.associations.application.commands.manage_associations import (
    AppointAdminCommand,
    CreateAssociationCommand,
    UpdateAssociationCommand,
)
from app.associations.application.commands.save_branding import (
    RemoveLogoCommand,
    SaveColorCommand,
    SaveLogoCommand,
)
from app.associations.application.commands.save_service_accounts import (
    GetServiceAccountsQuery,
    SaveServiceAccountsCommand,
)
from app.associations.application.dto.associations_dto import (
    AssociationMemberResponse,
    AssociationResponse,
    CreateAssociationRequest,
    JoinedAssociationResponse,
    JoinLinkResponse,
    UpdateAssociationRequest,
)
from app.associations.application.dto.branding_dto import (
    BrandingResponse,
    ColorRequest,
    PublicAssociationResponse,
    to_branding_response,
)
from app.associations.application.dto.service_accounts_dto import (
    ServiceAccountsRequest,
    ServiceAccountsResponse,
)
from app.associations.application.queries.get_associations import (
    GetAssociationMembersQuery,
    GetAssociationsQuery,
)
from app.associations.dependencies import (
    get_association_repo,
    get_logo_links,
    get_logo_preparer,
    get_logo_storage,
    get_service_accounts_repo,
)
from app.associations.domain.models.association import Association
from app.associations.domain.repositories.association_repository import AssociationRepository
from app.associations.domain.repositories.service_accounts_repository import ServiceAccountsRepository
from app.associations.domain.services.association_members import AssociationDefaults, AssociationMembers
from app.associations.domain.services.logos import LogoLinks, LogoPreparer, LogoStorage
from app.associations.infrastructure.gateways.finance_association_defaults import FinanceAssociationDefaults
from app.associations.infrastructure.gateways.identity_association_members import IdentityAssociationMembers
from app.config import settings
from app.identity.dependencies import (
    get_current_association,
    get_current_user,
    require_permission,
    require_superuser,
)
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.shared.dependencies import get_client_key, get_db_session, get_rate_limiter
from app.shared.domain.errors import NotFound
from app.shared.domain.services.rate_limiter import RateLimiter

associations_router = APIRouter()  # superusers
association_router = APIRouter()  # the admins of the association of the request
join_router = APIRouter()  # whoever has the link
public_logos_router = APIRouter()  # no account: shown in emails and public pages


# Built here: `app.identity.dependencies` already imports `app.associations.dependencies`.
async def get_association_members(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssociationMembers:
    return IdentityAssociationMembers(session)


async def get_association_defaults(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssociationDefaults:
    return FinanceAssociationDefaults(session)


Superuser = Annotated[User, Depends(require_superuser)]
AssociationManager = Annotated[User, Depends(require_permission(Permission.MANAGE_ASSOCIATION))]
CurrentAssociation = Annotated[Association, Depends(get_current_association)]
Repo = Annotated[AssociationRepository, Depends(get_association_repo)]
Accounts = Annotated[ServiceAccountsRepository, Depends(get_service_accounts_repo)]
Members = Annotated[AssociationMembers, Depends(get_association_members)]
Defaults = Annotated[AssociationDefaults, Depends(get_association_defaults)]
Links = Annotated[LogoLinks, Depends(get_logo_links)]
Logos = Annotated[LogoStorage, Depends(get_logo_storage)]
RateLimit = Annotated[RateLimiter, Depends(get_rate_limiter)]
ClientKey = Annotated[str, Depends(get_client_key)]


# ── Superusers ────────────────────────────────────────────
@associations_router.get(
    "/admin/associations", response_model=list[AssociationResponse], operation_id="get_associations"
)
async def get_associations(_: Superuser, repo: Repo):
    return await GetAssociationsQuery(repo).execute()


@associations_router.post(
    "/admin/associations",
    response_model=AssociationResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_association",
)
async def create_association(body: CreateAssociationRequest, _: Superuser, repo: Repo, defaults: Defaults):
    return await CreateAssociationCommand(repo, defaults).execute(body)


@associations_router.put(
    "/admin/associations/{association_id}",
    response_model=AssociationResponse,
    operation_id="update_association",
)
async def update_association(association_id: int, body: UpdateAssociationRequest, _: Superuser, repo: Repo):
    return await UpdateAssociationCommand(repo).execute(association_id, body)


@associations_router.get(
    "/admin/associations/{association_id}/members",
    response_model=list[AssociationMemberResponse],
    operation_id="get_association_members",
)
async def get_members(association_id: int, _: Superuser, repo: Repo, members: Members):
    """Names and emails only, to appoint admins."""
    return await GetAssociationMembersQuery(repo, members).execute(association_id)


@associations_router.put(
    "/admin/associations/{association_id}/admins/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="appoint_association_admin",
)
async def appoint_admin(association_id: int, user_id: uuid.UUID, _: Superuser, repo: Repo, members: Members):
    await AppointAdminCommand(repo, members).execute(association_id, user_id)


# ── Admins of the association ─────────────────────────────
@association_router.get(
    "/association/join-link", response_model=JoinLinkResponse, operation_id="get_join_link"
)
async def get_join_link(_: AssociationManager, association: CurrentAssociation):
    return JoinLinkResponse(secret=association.join_secret)


@association_router.post(
    "/association/join-link/replace", response_model=JoinLinkResponse, operation_id="replace_join_link"
)
async def replace_join_link(_: AssociationManager, association: CurrentAssociation, repo: Repo):
    return await ReplaceJoinLinkCommand(repo).execute(association)


@association_router.get(
    "/association/service-accounts",
    response_model=ServiceAccountsResponse,
    operation_id="get_service_accounts",
)
async def get_service_accounts(_: AssociationManager, repo: Accounts):
    return await GetServiceAccountsQuery(repo).execute()


@association_router.put(
    "/association/service-accounts",
    response_model=ServiceAccountsResponse,
    operation_id="save_service_accounts",
)
async def save_service_accounts(body: ServiceAccountsRequest, _: AssociationManager, repo: Accounts):
    return await SaveServiceAccountsCommand(repo).execute(body)


@association_router.get("/association/branding", response_model=BrandingResponse, operation_id="get_branding")
async def get_branding(_: AssociationManager, association: CurrentAssociation, links: Links):
    return to_branding_response(association, links)


@association_router.put(
    "/association/branding/color", response_model=BrandingResponse, operation_id="save_association_color"
)
async def save_color(
    body: ColorRequest, _: AssociationManager, association: CurrentAssociation, repo: Repo, links: Links
):
    return await SaveColorCommand(repo, links).execute(association, body)


@association_router.put(
    "/association/branding/logo", response_model=BrandingResponse, operation_id="save_association_logo"
)
async def save_logo(
    file: Annotated[UploadFile, File()],
    _: AssociationManager,
    association: CurrentAssociation,
    repo: Repo,
    preparer: Annotated[LogoPreparer, Depends(get_logo_preparer)],
    storage: Logos,
    links: Links,
):
    content = await file.read(settings.max_upload_size_bytes + 1)
    command = SaveLogoCommand(repo, preparer, storage, links, settings.max_upload_size_bytes)
    return await command.execute(association, content)


@association_router.delete(
    "/association/branding/logo", response_model=BrandingResponse, operation_id="remove_association_logo"
)
async def remove_logo(_: AssociationManager, association: CurrentAssociation, repo: Repo, links: Links):
    return await RemoveLogoCommand(repo, links).execute(association)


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
@join_router.get("/join/{secret}", response_model=PublicAssociationResponse, operation_id="get_join_preview")
async def get_join_preview(secret: str, client: ClientKey, repo: Repo, rate_limiter: RateLimit, links: Links):
    return await GetJoinPreviewQuery(repo, rate_limiter, links).execute(client, secret)


@join_router.post("/join/{secret}", response_model=JoinedAssociationResponse, operation_id="join_association")
async def join_association(
    secret: str,
    user: Annotated[User, Depends(get_current_user)],
    client: ClientKey,
    repo: Repo,
    members: Members,
    rate_limiter: RateLimit,
):
    return await JoinAssociationCommand(repo, members, rate_limiter).execute(client, secret, user.id)
