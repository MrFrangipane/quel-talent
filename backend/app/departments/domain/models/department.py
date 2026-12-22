import uuid
from dataclasses import dataclass
from decimal import Decimal

from app.shared.domain.money import ZERO


@dataclass
class Department:
    """A team of the association (« Pôle »): bar, technique, communication..."""

    name: str
    icon: str
    id: int | None = None


@dataclass
class DepartmentBudget:
    """Budget allocated to a department for one occurrence, with its chief and deputies.

    Not persisted until first edited: `id` is None for a department without a stored allocation.
    """

    department_id: int
    occurrence_id: int
    allocated_budget: Decimal = ZERO
    chief_user_id: uuid.UUID | None = None
    deputy_chief_user_id: uuid.UUID | None = None
    deputy_chief_2_user_id: uuid.UUID | None = None
    id: int | None = None
