from app.finance.application.actor import Actor
from app.finance.application.commands.submit_proof import check_allocation
from app.finance.application.dto.finance_dto import (
    IncomeProofResponse,
    UpdateIncomeProofRequest,
    to_income_proof_response,
)
from app.finance.domain.repositories.proof_repository import IncomeProofRepository
from app.finance.domain.repositories.reference_repository import IncomeTypeRepository
from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation, PermissionDenied


class UpdateIncomeProofCommand:
    def __init__(
        self, repo: IncomeProofRepository, type_repo: IncomeTypeRepository, directory: FinanceDirectory
    ):
        self._repo = repo
        self._type_repo = type_repo
        self._directory = directory

    async def execute(self, proof_id: int, body: UpdateIncomeProofRequest) -> IncomeProofResponse | None:
        proof = await self._repo.find_income_proof_by_id(proof_id)
        if proof is None:
            return None
        await check_allocation(self._directory, body.event_id, body.occurrence_id, body.department_id)
        if await self._type_repo.find_income_type_by_id(body.income_type_id) is None:
            raise BusinessRuleViolation("Type de recette inconnu")
        proof.event_id = body.event_id
        proof.occurrence_id = body.occurrence_id
        proof.department_id = body.department_id
        proof.income_type_id = body.income_type_id
        proof.amount = round(body.amount, 2)
        proof.date = body.date
        proof.description = body.description.strip()
        return to_income_proof_response(await self._repo.save_income_proof(proof))


class SetIncomeProofDeletedCommand:
    def __init__(self, repo: IncomeProofRepository):
        self._repo = repo

    async def execute(self, actor: Actor, proof_id: int, deleted: bool) -> IncomeProofResponse | None:
        proof = await self._repo.find_income_proof_by_id(proof_id)
        if proof is None:
            return None
        if not actor.can_edit(proof.user_id):
            raise PermissionDenied("Vous ne pouvez modifier que vos propres recettes")
        proof.is_deleted = deleted
        return to_income_proof_response(await self._repo.save_income_proof(proof))
