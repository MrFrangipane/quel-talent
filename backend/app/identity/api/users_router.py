import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import settings
from app.identity.application.commands.send_test_email import SendTestEmailCommand
from app.identity.application.commands.update_user import UpdateUserCommand
from app.identity.application.dto.identity_dto import (
    TestEmailResponse,
    UpdateUserRequest,
    UserNameResponse,
    UserResponse,
)
from app.identity.application.queries.get_users import GetUserNamesQuery, GetUsersQuery
from app.identity.dependencies import (
    get_current_organization,
    get_organization_email_sender,
    get_user_repo,
    require_permission,
)
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.organizations.dependencies import get_logo_links
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.services.logos import LogoLinks
from app.shared.dependencies import get_template_renderer
from app.shared.domain.services.email_sender import EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer

router = APIRouter()


@router.get("/users", response_model=list[UserResponse], operation_id="get_users")
async def get_users(
    _: Annotated[User, Depends(require_permission(Permission.READ_USERS))],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
):
    return await GetUsersQuery(repo).execute()


@router.get("/users/names", response_model=list[UserNameResponse], operation_id="get_user_names")
async def get_user_names(
    _: Annotated[User, Depends(require_permission(Permission.READ_EVENTS))],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
):
    """Shows who the department chiefs are, without anyone's email or roles."""
    return await GetUserNamesQuery(repo).execute()


@router.put("/users/{user_id}", response_model=UserResponse, operation_id="update_user")
async def update_user(
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    current_user: Annotated[User, Depends(require_permission(Permission.MANAGE_USERS))],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
):
    return await UpdateUserCommand(repo).execute(current_user, user_id, body)


@router.post("/users/test-email", response_model=TestEmailResponse, operation_id="send_test_email")
async def send_test_email(
    _: Annotated[User, Depends(require_permission(Permission.MANAGE_USERS))],
    organization: Annotated[Organization, Depends(get_current_organization)],
    logo_links: Annotated[LogoLinks, Depends(get_logo_links)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    email_sender: Annotated[EmailSender, Depends(get_organization_email_sender)],
    renderer: Annotated[TemplateRenderer, Depends(get_template_renderer)],
):
    return await SendTestEmailCommand(
        repo,
        email_sender,
        renderer,
        organization.name,
        settings.organization_url(organization.slug),
        logo_links.url(organization.logo_token),
        _subject_prefix(),
    ).execute()


def _subject_prefix() -> str:
    return f"[{settings.environment_label}] " if settings.environment_label else ""
