import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.domain.models.proof import ExpenseProof, IncomeProof, StoredFile
from app.finance.domain.repositories.proof_repository import ExpenseProofRepository, IncomeProofRepository
from app.finance.infrastructure.persistence.sqlalchemy_finance_orm import ExpenseProofORM, IncomeProofORM

_EXPENSE_FIELDS = (
    "user_id",
    "event_id",
    "occurrence_id",
    "department_id",
    "expense_type_id",
    "state_id",
    "report_id",
    "amount",
    "date",
    "description",
    "comment",
    "reviewed_by_user_id",
    "reviewed_at",
    "is_internal",
    "is_deleted",
)
_INCOME_FIELDS = (
    "user_id",
    "event_id",
    "occurrence_id",
    "department_id",
    "income_type_id",
    "amount",
    "date",
    "description",
    "is_deleted",
)


class SqlAlchemyExpenseProofRepository(ExpenseProofRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_all_expense_proofs(
        self,
        occurrence_id: int | None = None,
        user_id: uuid.UUID | None = None,
        include_internal: bool = True,
    ) -> list[ExpenseProof]:
        query = select(ExpenseProofORM)
        if occurrence_id is not None:
            query = query.where(ExpenseProofORM.occurrence_id == occurrence_id)
        if user_id is not None:
            query = query.where(ExpenseProofORM.user_id == user_id)
        if not include_internal:
            query = query.where(ExpenseProofORM.is_internal.is_(False))
        result = await self._session.execute(
            query.order_by(ExpenseProofORM.date.desc(), ExpenseProofORM.id.desc())
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def find_expense_proof_by_id(self, proof_id: int) -> ExpenseProof | None:
        row = await self._session.get(ExpenseProofORM, proof_id)
        return self._to_domain(row) if row else None

    async def save_expense_proof(self, proof: ExpenseProof) -> ExpenseProof:
        orm = await self._session.get(ExpenseProofORM, proof.id) if proof.id else None
        if orm is None:
            orm = ExpenseProofORM()
            self._session.add(orm)
        for attribute in _EXPENSE_FIELDS:
            setattr(orm, attribute, getattr(proof, attribute))
        orm.upload_folder = proof.file.folder
        orm.filename = proof.file.filename
        orm.page_count = proof.file.page_count
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: ExpenseProofORM) -> ExpenseProof:
        return ExpenseProof(
            id=orm.id,
            file=StoredFile(folder=orm.upload_folder, filename=orm.filename, page_count=orm.page_count),
            **{attribute: getattr(orm, attribute) for attribute in _EXPENSE_FIELDS},
        )


class SqlAlchemyIncomeProofRepository(IncomeProofRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def find_all_income_proofs(self, occurrence_id: int | None = None) -> list[IncomeProof]:
        query = select(IncomeProofORM)
        if occurrence_id is not None:
            query = query.where(IncomeProofORM.occurrence_id == occurrence_id)
        result = await self._session.execute(
            query.order_by(IncomeProofORM.date.desc(), IncomeProofORM.id.desc())
        )
        return [self._to_domain(row) for row in result.scalars()]

    async def find_income_proof_by_id(self, proof_id: int) -> IncomeProof | None:
        row = await self._session.get(IncomeProofORM, proof_id)
        return self._to_domain(row) if row else None

    async def save_income_proof(self, proof: IncomeProof) -> IncomeProof:
        orm = await self._session.get(IncomeProofORM, proof.id) if proof.id else None
        if orm is None:
            orm = IncomeProofORM()
            self._session.add(orm)
        for attribute in _INCOME_FIELDS:
            setattr(orm, attribute, getattr(proof, attribute))
        orm.upload_folder = proof.file.folder
        orm.filename = proof.file.filename
        orm.page_count = proof.file.page_count
        await self._session.flush()
        return self._to_domain(orm)

    # ── Mappers ───────────────────────────────────────────
    @staticmethod
    def _to_domain(orm: IncomeProofORM) -> IncomeProof:
        return IncomeProof(
            id=orm.id,
            file=StoredFile(folder=orm.upload_folder, filename=orm.filename, page_count=orm.page_count),
            **{attribute: getattr(orm, attribute) for attribute in _INCOME_FIELDS},
        )
