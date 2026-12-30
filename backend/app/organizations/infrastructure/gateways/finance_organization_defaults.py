from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.application.commands.create_default_reference_data import CreateDefaultReferenceDataCommand
from app.finance.infrastructure.persistence.sqlalchemy_reference_repository import (
    SqlAlchemyExpenseTypeRepository,
    SqlAlchemyIncomeTypeRepository,
    SqlAlchemyProofStateRepository,
)
from app.organizations.domain.models.organization import Organization
from app.organizations.domain.services.organization_members import OrganizationDefaults
from app.shared.persistence.organization_scope import enter_organization


class FinanceOrganizationDefaults(OrganizationDefaults):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, organization: Organization) -> None:
        enter_organization(self._session, organization.id)
        await CreateDefaultReferenceDataCommand(
            SqlAlchemyProofStateRepository(self._session),
            SqlAlchemyExpenseTypeRepository(self._session),
            SqlAlchemyIncomeTypeRepository(self._session),
        ).execute()
