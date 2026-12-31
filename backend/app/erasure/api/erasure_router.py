from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.erasure.application.commands.delete_organization import (
    DeleteOrganizationCommand,
    DeleteOrganizationRequest,
)
from app.erasure.dependencies import get_file_remover, get_organization_data
from app.erasure.domain.services.ports import FileRemover, OrganizationData
from app.identity.dependencies import require_superuser
from app.identity.domain.models.user import User
from app.organizations.dependencies import get_organization_repo
from app.organizations.domain.repositories.organization_repository import OrganizationRepository
from app.shared.dependencies import get_unit_of_work
from app.shared.domain.services.unit_of_work import UnitOfWork

router = APIRouter()


# Not DELETE: it takes a body, the name typed again.
@router.post(
    "/admin/organizations/{organization_id}/delete",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_organization",
)
async def delete_organization(
    organization_id: int,
    body: DeleteOrganizationRequest,
    _: Annotated[User, Depends(require_superuser)],
    repo: Annotated[OrganizationRepository, Depends(get_organization_repo)],
    data: Annotated[OrganizationData, Depends(get_organization_data)],
    files: Annotated[FileRemover, Depends(get_file_remover)],
    unit_of_work: Annotated[UnitOfWork, Depends(get_unit_of_work)],
):
    """For good, with everything in it. Refused while a real organization is active."""
    await DeleteOrganizationCommand(repo, data, files, unit_of_work).execute(organization_id, body)
