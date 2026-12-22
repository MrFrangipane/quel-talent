from app.finance.domain.services.finance_directory import FinanceDirectory
from app.shared.domain.errors import BusinessRuleViolation


async def check_allocation(
    directory: FinanceDirectory, event_id: int, occurrence_id: int, department_id: int | None
) -> None:
    """Raise when the occurrence does not exist, belongs to another event, or the department is unknown.

    No department is accepted here (general income); expenses check for one themselves."""
    label = await directory.find_occurrence_label(occurrence_id)
    if label is None or label.event_id != event_id:
        raise BusinessRuleViolation("Occurrence inconnue pour cet évènement")
    if department_id is not None and department_id not in await directory.department_names():
        raise BusinessRuleViolation("Pôle inconnu")
