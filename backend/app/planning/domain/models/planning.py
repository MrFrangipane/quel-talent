import datetime
import uuid
from dataclasses import dataclass, field, replace

from app.shared.domain.errors import BusinessRuleViolation, PermissionDenied

# An evening goes past midnight: what starts before this hour belongs to the night of the chosen day.
NIGHT_ENDS_AT = datetime.time(5)
# More than that is a typing mistake, not a series of shifts.
MAX_SERIES = 50


@dataclass
class Volunteer:
    """Someone who can be assigned to missions, of any edition. They may have no account."""

    name: str
    emoji: str = ""
    user_id: uuid.UUID | None = None  # an account belongs to one volunteer at most
    is_archived: bool = False  # no longer offered, but past plannings still show them
    id: int | None = None


@dataclass
class Assignment:
    """One volunteer on one mission. `note` is about them there: « arrive à 16h »."""

    volunteer: Volunteer
    note: str = ""


@dataclass
class Mission:
    """Something to do in one edition, with or without a time (« Caisse 20:30 – 21:30 », « VJ »).

    `day` is the day it is planned under, not always the one of the clock: see `starts_at`."""

    edition_id: int
    title: str
    department_id: int | None = None
    day: datetime.date | None = None
    start: datetime.time | None = None
    end: datetime.time | None = None
    place: str = ""
    people_needed: int | None = None  # None: no target
    note: str = ""
    assignments: list[Assignment] = field(default_factory=list)
    id: int | None = None

    def check(self) -> None:
        if self.start and not self.day:
            raise BusinessRuleViolation("Une mission avec une heure de début a besoin d'un jour")
        if self.end and not self.start:
            raise BusinessRuleViolation("Une mission avec une heure de fin a besoin d'une heure de début")

    @property
    def starts_at(self) -> datetime.datetime | None:
        """When it really starts: 00:30 on the 30th is in the night of the 30th to the 31st."""
        if self.day is None or self.start is None:
            return None
        starts_at = datetime.datetime.combine(self.day, self.start)
        return starts_at + datetime.timedelta(days=1) if self.start < NIGHT_ENDS_AT else starts_at

    @property
    def ends_at(self) -> datetime.datetime | None:
        """An end at or before the start is on the next day."""
        starts_at = self.starts_at
        if starts_at is None or self.end is None:
            return None
        ends_at = datetime.datetime.combine(starts_at.date(), self.end)
        return ends_at if ends_at > starts_at else ends_at + datetime.timedelta(days=1)

    def is_over(self, edition_date: datetime.date, now: datetime.datetime) -> bool:
        """`now` in French time. What is not said is taken wide, as on the home page (`missionSpan`): without
        an end, until the end of the night; without a day, that of the edition."""
        next_day = (self.day or edition_date) + datetime.timedelta(days=1)
        return now >= (self.ends_at or datetime.datetime.combine(next_day, NIGHT_ENDS_AT))

    @property
    def order(self) -> tuple:
        """Without a day first, then by day; in a day, without a time first, then by time. Otherwise as they
        were entered: « Montage » comes before « Démontage »."""
        return (
            self.day or datetime.date.min,
            self.starts_at or datetime.datetime.min,
            self.ends_at or datetime.datetime.max,
            self.id or 0,
        )

    def split(self, every: datetime.timedelta) -> list["Mission"]:
        """The same mission as successive shifts, from its start to its end. The last one is shorter when
        the period does not divide evenly."""
        starts_at, ends_at = self.starts_at, self.ends_at
        if starts_at is None or ends_at is None:
            raise BusinessRuleViolation("Une série a besoin d'une heure de début et d'une heure de fin")
        shifts = []
        while starts_at < ends_at:
            if len(shifts) == MAX_SERIES:
                raise BusinessRuleViolation(f"Une série compte au plus {MAX_SERIES} missions")
            shift_end = min(starts_at + every, ends_at)
            is_night = starts_at.time() < NIGHT_ENDS_AT
            day = starts_at.date() - datetime.timedelta(days=1) if is_night else starts_at.date()
            shifts.append(
                replace(self, day=day, start=starts_at.time(), end=shift_end.time(), assignments=[])
            )
            starts_at = shift_end
        return shifts

    def assignment_of(self, volunteer_id: int) -> Assignment | None:
        return next((a for a in self.assignments if a.volunteer.id == volunteer_id), None)


@dataclass(frozen=True)
class PlanningEditor:
    """What someone may change in the planning of one edition: everything, or the missions and tasks of the
    departments they lead there (chief or deputy)."""

    edits_all: bool = False
    department_ids: frozenset[int] = frozenset()

    def can_edit(self, department_id: int | None) -> bool:
        return self.edits_all or department_id in self.department_ids

    def check_can_edit(self, department_id: int | None) -> None:
        if not self.can_edit(department_id):
            raise PermissionDenied("Vous ne pouvez modifier que ce qui concerne vos pôles")
