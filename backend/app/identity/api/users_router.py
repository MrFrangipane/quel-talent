import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import settings
from app.identity.application.commands.send_test_email import SendTestEmailCommand
from app.identity.application.commands.update_user import UpdateUserCommand
from app.identity.application.dto.identity_dto import TestEmailResponse, UpdateUserRequest, UserResponse
from app.identity.application.queries.get_users import GetUsersQuery
from app.identity.dependencies import get_user_repo, require_admin, require_staff_or_accountant
from app.identity.domain.models.user import User
from app.identity.domain.repositories.user_repository import UserRepository
from app.shared.dependencies import get_email_sender, get_template_renderer
from app.shared.domain.services.email_sender import EmailSender
from app.shared.domain.services.template_renderer import TemplateRenderer

router = APIRouter()


@router.get("/users", response_model=list[UserResponse], operation_id="get_users")
async def get_users(
    _: Annotated[User, Depends(require_staff_or_accountant)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
):
    return await GetUsersQuery(repo).execute()


@router.put("/users/{user_id}", response_model=UserResponse, operation_id="update_user")
async def update_user(
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    current_user: Annotated[User, Depends(require_admin)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
):
    result = await UpdateUserCommand(repo).execute(current_user, user_id, body)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return result


@router.post("/users/test-email", response_model=TestEmailResponse, operation_id="send_test_email")
async def send_test_email(
    _: Annotated[User, Depends(require_admin)],
    repo: Annotated[UserRepository, Depends(get_user_repo)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
    renderer: Annotated[TemplateRenderer, Depends(get_template_renderer)],
):
    return await SendTestEmailCommand(
        repo, email_sender, renderer, settings.home_url, settings.logo_url, _subject_prefix()
    ).execute()


def _subject_prefix() -> str:
    return f"[{settings.environment_label}] " if settings.environment_label else ""
