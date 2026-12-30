import datetime
import uuid
from dataclasses import dataclass

from app.planning.domain.models.planning import Volunteer
from app.shared.domain.clock import utc_now


@dataclass
class Task:
    """Something to get done for an edition before a date (« Réserver le camion »). What happens at a given
    time is a mission.

    One person is in charge, not several: otherwise each thinks the other is on it."""

    edition_id: int
    title: str
    department_id: int | None = None
    assignee: Volunteer | None = None
    due: datetime.date | None = None
    note: str = ""
    done_at: datetime.datetime | None = None
    done_by_user_id: uuid.UUID | None = None
    id: int | None = None

    def is_assigned_to(self, user_id: uuid.UUID) -> bool:
        return self.assignee is not None and self.assignee.user_id == user_id

    def set_done(self, is_done: bool, user_id: uuid.UUID) -> None:
        """Ticking it twice keeps who did it first."""
        if is_done == (self.done_at is not None):
            return
        self.done_at = utc_now() if is_done else None
        self.done_by_user_id = user_id if is_done else None

    @property
    def order(self) -> tuple:
        """By due date, those without one last."""
        return (self.due or datetime.date.max, self.id or 0)
