from app.finance.application.dto.finance_dto import (
    IncomeProofResponse,
    UpdateIncomeProofRequest,
    to_income_proof_response,
)
from app.finance.domain.models.actor import Actor
from app.finance.domain.repositories.proof_repository import IncomeProofRepository
from app.finance.domain.repositories.reference_repository import IncomeTypeRepository
from app.finance.domain.services.allocation_rules import check_allocation
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation, NotFound


class UpdateIncomeProofCommand:
    def __init__(
        self, repo: IncomeProofRepository, type_repo: IncomeTypeRepository, directory: FinanceDirectory
    ):
        self._repo = repo
        self._type_repo = type_repo
        self._directory = directory

    async def execute(self, proof_id: int, body: UpdateIncomeProofRequest) -> IncomeProofResponse:
        proof = await self._repo.find_income_proof_by_id(proof_id)
        if proof is None:
            raise NotFound("Income proof not found")
        await check_allocation(self._directory, body.event_id, body.edition_id, body.department_id)
        if await self._type_repo.find_income_type_by_id(body.income_type_id) is None:
            raise BusinessRuleViolation("Type de recette inconnu")
        proof.event_id = body.event_id
        proof.edition_id = body.edition_id
        proof.department_id = body.department_id
        proof.income_type_id = body.income_type_id
        proof.amount = body.amount
        proof.date = body.date
        proof.description = body.description.strip()
        return to_income_proof_response(await self._repo.save_income_proof(proof))


class SetIncomeProofDeletedCommand:
    def __init__(self, repo: IncomeProofRepository):
        self._repo = repo

    async def execute(self, actor: Actor, proof_id: int, deleted: bool) -> IncomeProofResponse:
        proof = await self._repo.find_income_proof_by_id(proof_id)
        if proof is None:
            raise NotFound("Income proof not found")
        proof.set_deleted(deleted, actor)
        return to_income_proof_response(await self._repo.save_income_proof(proof))
