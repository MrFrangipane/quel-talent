from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.erasure.dependencies import get_organization_data
from app.erasure.domain.services.ports import OrganizationData
from app.identity.dependencies import require_superuser
from app.identity.domain.models.user import User
from app.organizations.api.organizations_router import get_organization_defaults
from app.organizations.application.commands.manage_organizations import CreateOrganizationCommand
from app.organizations.application.dto.organizations_dto import (
    CreateOrganizationRequest,
    OrganizationResponse,
)
from app.organizations.dependencies import get_organization_repo
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.organizations.domain.services.organization_members import OrganizationDefaults
from app.sandbox.application.commands.manage_sandboxes import CreateSandboxCommand, ResetSandboxCommand
from app.sandbox.application.sample_data import SampleData
from app.sandbox.dependencies import get_sample_data, get_sandbox_files
from app.sandbox.domain.services.ports import SandboxFiles
from app.shared.dependencies import get_unit_of_work
from app.shared.domain.clock import to_french_time, utc_now
from app.shared.domain.services.unit_of_work import UnitOfWork

router = APIRouter()

Superuser = Annotated[User, Depends(require_superuser)]
Repo = Annotated[OrganizationRepository, Depends(get_organization_repo)]
Defaults = Annotated[OrganizationDefaults, Depends(get_organization_defaults)]
Files = Annotated[SandboxFiles, Depends(get_sandbox_files)]
Sample = Annotated[SampleData, Depends(get_sample_data)]


@router.post(
    "/admin/sandboxes",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_sandbox",
)
async def create_sandbox(
    body: CreateOrganizationRequest,
    _: Superuser,
    repo: Repo,
    defaults: Defaults,
    files: Files,
    sample_data: Sample,
):
    """An organization to try the app, filled with sample data."""
    create = CreateOrganizationCommand(repo, defaults)
    return await CreateSandboxCommand(repo, create, sample_data, files).execute(
        body, to_french_time(utc_now()).date()
    )


@router.post(
    "/admin/sandboxes/{organization_id}/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="reset_sandbox",
)
async def reset_sandbox(
    organization_id: int,
    _: Superuser,
    repo: Repo,
    defaults: Defaults,
    data: Annotated[OrganizationData, Depends(get_organization_data)],
    files: Files,
    sample_data: Sample,
    unit_of_work: Annotated[UnitOfWork, Depends(get_unit_of_work)],
):
    """Erases everything in it and fills it again. Refused for any organization that is not a sandbox."""
    await ResetSandboxCommand(repo, defaults, data, files, sample_data, unit_of_work).execute(
        organization_id, to_french_time(utc_now()).date()
    )
