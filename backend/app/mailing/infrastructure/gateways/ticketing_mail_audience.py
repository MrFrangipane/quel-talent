from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.mailing.domain.models.recipient import (
    Audience,
    AudienceOccurrence,
    RecipientContext,
    RecipientTeam,
    attendee_contact_key,
    invitee_contact_key,
)
from app.mailing.domain.services.mail_audience import MailAudience
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.domain.models.attendee import Attendee
from app.ticketing.domain.models.invitee import normalize_email
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.repositories.invitee_repository import InviteeRepository
from app.ticketing.domain.services.invitee_matching import match_invitees
from app.ticketing.domain.services.invitee_waitlist import WAITING_STATES
from app.ticketing.domain.services.occurrence_directory import TicketedOccurrence


class TicketingMailAudience(MailAudience):
    """Contacts as the ticketing pages show them: the invite list matched with the ticket holders, who are
    merged with their staff flag and team."""

    def __init__(
        self,
        event_repo: EventRepository,
        occurrence_repo: OccurrenceRepository,
        catalog: TicketingCatalog,
        assignment_repo: AttendeeAssignmentRepository,
        team_repo: TeamRepository,
        invitee_repo: InviteeRepository,
    ):
        self._event_repo = event_repo
        self._occurrence_repo = occurrence_repo
        self._catalog = catalog
        self._assignment_repo = assignment_repo
        self._team_repo = team_repo
        self._invitee_repo = invitee_repo

    async def load(self, occurrence_id: int) -> Audience | None:
        occurrence = await self._occurrence_repo.find_occurrence_by_id(occurrence_id)
        if occurrence is None or occurrence.is_deleted:
            return None
        event = await self._event_repo.find_event_by_id(occurrence.event_id)
        audience_occurrence = AudienceOccurrence(
            id=occurrence_id,
            name=occurrence.name,
            date=occurrence.date,
            event_name=event.name if event else "",
            ticket_url=await self._ticket_url(list(occurrence.helloasso_slugs)),
        )
        ticketed = TicketedOccurrence(
            id=occurrence_id,
            event_name=audience_occurrence.event_name,
            occurrence_name=occurrence.name,
            helloasso_slugs=list(occurrence.helloasso_slugs),
        )
        teams = {
            team.id: RecipientTeam(team.id, team.name, team.color)
            for team in await self._team_repo.get_all_teams(occurrence_id)
        }
        attendees = await load_attendees(ticketed, self._catalog, self._assignment_repo)
        matching = match_invitees(await self._invitee_repo.get_invitees(occurrence_id), attendees)

        def ticket_fields(attendee: Attendee) -> dict:
            return {
                "attendee_id": attendee.id,
                "has_ticket": True,
                "is_staff": attendee.is_staff,
                "team": teams.get(attendee.team_id) if attendee.team_id is not None else None,
                "options": tuple(attendee.paid_options),
                "order_id": attendee.order_id,
            }

        states = matching.states()
        recipients: list[RecipientContext] = []
        for match in matching.invitees:
            invitee, person = match.invitee, match.person
            assert invitee.id is not None
            named = bool(invitee.first_name or invitee.last_name)
            state, position = states[invitee.id]
            recipients.append(
                RecipientContext(
                    contact_key=invitee_contact_key(invitee.id),
                    email=invitee.email,
                    first_name=invitee.first_name if named or person is None else person.name,
                    last_name=invitee.last_name if named or person is None else person.surname,
                    occurrence=audience_occurrence,
                    invitee_id=invitee.id,
                    is_invited=True,
                    group=invitee.group,
                    invitee_state=state.value,
                    is_waitlisted=state in WAITING_STATES,
                    waitlist_position=position,
                    waitlisted_at=invitee.waitlisted_at,
                    offered_at=invitee.offered_at,
                    declined_at=invitee.declined_at,
                    **(ticket_fields(person) if person else {"has_ticket": match.has_ticket}),
                )
            )
        recipients.extend(
            RecipientContext(
                contact_key=attendee_contact_key(attendee.id),
                email=normalize_email(attendee.email),
                first_name=attendee.name,
                last_name=attendee.surname,
                occurrence=audience_occurrence,
                **ticket_fields(attendee),
            )
            for attendee in matching.uninvited
        )
        return Audience(occurrence=audience_occurrence, recipients=recipients)

    async def _ticket_url(self, slugs: list[str]) -> str:
        event = await self._catalog.get_event(slugs[0]) if slugs else None
        return event.url if event else ""
