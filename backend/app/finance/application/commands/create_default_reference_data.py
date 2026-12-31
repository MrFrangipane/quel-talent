from app.finance.domain.models.proof_state import ProofState
from app.finance.domain.models.reference import ExpenseType, IncomeType
from app.finance.domain.repositories.reference_repository import (
    ExpenseTypeRepository,
    IncomeTypeRepository,
    ProofStateRepository,
)


def default_proof_states() -> list[ProofState]:
    return [
        ProofState(
            name="En attente",
            description="Justificatif reçu, en attente de vérification",
            icon="pi pi-hourglass",
            color="warn",
            is_default=True,
            editable_by_owner=True,
        ),
        ProofState(
            name="Validé",
            description="Vérifié, à rembourser dans la prochaine note de frais",
            icon="pi pi-check",
            color="info",
            valid_for_report=True,
        ),
        ProofState(
            name="Payé",
            description="Remboursé via une note de frais",
            icon="pi pi-wallet",
            color="success",
            allow_manual_assignation=False,
            valid_for_report=True,
            mark_as_paid=True,
        ),
        ProofState(
            name="Rejeté",
            description="Refusé par la trésorerie (voir le commentaire)",
            icon="pi pi-times",
            color="danger",
            require_comment=True,
            valid_for_budget=False,
            editable_by_owner=True,
        ),
    ]


# (name, emoji). What the money is about (transport, catering…) is said by the
# department, not by the type.
_RENTAL_AND_SERVICE = [("Location de matériel", "🕒"), ("Prestation de service", "👤")]
DEFAULT_EXPENSE_TYPES = [("Achat de matériel", "🛒"), *_RENTAL_AND_SERVICE]
DEFAULT_INCOME_TYPES = [("Vente", "💳"), *_RENTAL_AND_SERVICE]


class CreateDefaultReferenceDataCommand:
    """What a new organization starts with: expenses cannot be submitted without a type, nor
    reviewed without proof states. Its admins then change them as they like."""

    def __init__(
        self,
        state_repo: ProofStateRepository,
        expense_type_repo: ExpenseTypeRepository,
        income_type_repo: IncomeTypeRepository,
    ):
        self._state_repo = state_repo
        self._expense_type_repo = expense_type_repo
        self._income_type_repo = income_type_repo

    async def execute(self) -> None:
        for state in default_proof_states():
            await self._state_repo.save_state(state)
        for name, emoji in DEFAULT_EXPENSE_TYPES:
            await self._expense_type_repo.save_expense_type(ExpenseType(name=name, emoji=emoji))
        for name, emoji in DEFAULT_INCOME_TYPES:
            await self._income_type_repo.save_income_type(IncomeType(name=name, emoji=emoji))
