from dataclasses import dataclass, field
from enum import StrEnum

from app.mailing.domain.models.recipient import RecipientContext, attendee_contact_key


class AudienceKind(StrEnum):
    TICKET_HOLDERS = "ticket_holders"  # every ticket holder, invited or not
    INVITED_WITHOUT_TICKET = "invited_without_ticket"  # invitees who have not bought yet
    INVITED = "invited"  # every invitee
    EVERYONE = "everyone"  # invitees and ticket holders nobody invited
    WAITLISTED = "waitlisted"  # invitees waiting or offered a place (no ticket, not declined)


class StaffFilter(StrEnum):
    ALL = "all"
    ONLY = "only"
    EXCLUDE = "exclude"


@dataclass(frozen=True)
class RecipientFilter:
    """Which contacts of the occurrence receive a campaign:
    - audience: ticket holders (the default, and the meaning of filters stored before invite lists),
      invitees without a ticket, every invitee, or everyone;
    - groups: invitees of one of these groups (empty keeps everyone);
    - teams: in one of `team_ids`, or without a team when `include_no_team`;
    - staff: everyone, only staff, or no staff;
    - options: paid at least one of `option_titles`;
    - not_received_series: leaves out contacts who received a campaign of these series (planning checks it);
    - contact_keys: only these contacts (a selection made in the contacts page); empty keeps everyone. A key
      `attendee:<id>` also matches the invitee who is that ticket holder now;
    - states: only contacts in one of these states (`RecipientContext.contact_state`, the invite list's
      status filter); empty keeps everyone.
    Team, staff and option criteria, when set, keep only ticket holders."""

    occurrence_id: int
    team_ids: frozenset[int] = field(default_factory=frozenset)
    include_no_team: bool = False
    staff: StaffFilter = StaffFilter.ALL
    option_titles: frozenset[str] = field(default_factory=frozenset)
    audience: AudienceKind = AudienceKind.TICKET_HOLDERS
    groups: frozenset[str] = field(default_factory=frozenset)
    not_received_series: frozenset[int] = field(default_factory=frozenset)
    contact_keys: frozenset[str] = field(default_factory=frozenset)
    states: frozenset[str] = field(default_factory=frozenset)

    @property
    def uses_ticket_criteria(self) -> bool:
        return bool(
            self.team_ids or self.include_no_team or self.staff != StaffFilter.ALL or self.option_titles
        )

    def _in_audience(self, recipient: RecipientContext) -> bool:
        match self.audience:
            case AudienceKind.TICKET_HOLDERS:
                return recipient.is_holder
            case AudienceKind.INVITED_WITHOUT_TICKET:
                return recipient.is_invited and not recipient.has_ticket
            case AudienceKind.INVITED:
                return recipient.is_invited
            case AudienceKind.EVERYONE:
                return True
            case AudienceKind.WAITLISTED:
                return recipient.is_invited and recipient.is_waitlisted

    def _in_selection(self, recipient: RecipientContext) -> bool:
        if not self.contact_keys or recipient.contact_key in self.contact_keys:
            return True
        return (
            recipient.attendee_id is not None
            and attendee_contact_key(recipient.attendee_id) in self.contact_keys
        )

    def matches(self, recipient: RecipientContext) -> bool:
        if not self._in_audience(recipient) or not self._in_selection(recipient):
            return False
        if self.states and recipient.contact_state not in self.states:
            return False
        if self.groups and not (recipient.is_invited and recipient.group in self.groups):
            return False
        if self.uses_ticket_criteria and not recipient.is_holder:
            return False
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
