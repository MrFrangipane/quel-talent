from sqlalchemy.ext.asyncio import AsyncSession

from app.associations.domain.models.association import Association
from app.associations.domain.services.association_members import AssociationDefaults
from app.finance.application.commands.create_default_reference_data import CreateDefaultReferenceDataCommand
from app.finance.infrastructure.persistence.sqlalchemy_reference_repository import (
    SqlAlchemyExpenseTypeRepository,
    SqlAlchemyIncomeTypeRepository,
    SqlAlchemyProofStateRepository,
)
from app.shared.persistence.association_scope import enter_association


class FinanceAssociationDefaults(AssociationDefaults):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, association: Association) -> None:
        enter_association(self._session, association.id)
        await CreateDefaultReferenceDataCommand(
            SqlAlchemyProofStateRepository(self._session),
            SqlAlchemyExpenseTypeRepository(self._session),
            SqlAlchemyIncomeTypeRepository(self._session),
        ).execute()
