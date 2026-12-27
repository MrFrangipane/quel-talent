from dataclasses import dataclass, field
from enum import StrEnum

from app.mailing.domain.models.recipient import RecipientContext


class StaffFilter(StrEnum):
    ALL = "all"
    ONLY = "only"
    EXCLUDE = "exclude"


@dataclass(frozen=True)
class RecipientFilter:
    """Which attendees of the occurrence receive a campaign. Each criterion left empty keeps everyone:
    - teams: in one of `team_ids`, or without a team when `include_no_team`;
    - staff: everyone, only staff, or no staff;
    - options: paid at least one of `option_titles`."""

    occurrence_id: int
    team_ids: frozenset[int] = field(default_factory=frozenset)
    include_no_team: bool = False
    staff: StaffFilter = StaffFilter.ALL
    option_titles: frozenset[str] = field(default_factory=frozenset)

    def matches(self, recipient: RecipientContext) -> bool:
        if self.team_ids or self.include_no_team:
            team_id = recipient.team.id if recipient.team else None
            if not (team_id in self.team_ids or (team_id is None and self.include_no_team)):
                return False
        if self.staff == StaffFilter.ONLY and not recipient.is_staff:
            return False
        if self.staff == StaffFilter.EXCLUDE and recipient.is_staff:
            return False
        return not self.option_titles or bool(self.option_titles & set(recipient.options))

    def select(self, recipients: list[RecipientContext]) -> list[RecipientContext]:
        return [r for r in recipients if self.matches(r)]
