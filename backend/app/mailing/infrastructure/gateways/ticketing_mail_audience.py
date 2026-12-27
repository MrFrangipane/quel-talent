from app.events.domain.repositories.event_repository import EventRepository, OccurrenceRepository
from app.mailing.domain.models.recipient import Audience, AudienceOccurrence, RecipientContext, RecipientTeam
from app.mailing.domain.services.mail_audience import MailAudience
from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.application.attendee_loader import load_attendees
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository, TeamRepository
from app.ticketing.domain.services.occurrence_directory import TicketedOccurrence


class TicketingMailAudience(MailAudience):
    """Attendees as the ticketing pages show them: ticket holders merged with their staff flag and team."""

    def __init__(
        self,
        event_repo: EventRepository,
        occurrence_repo: OccurrenceRepository,
        catalog: TicketingCatalog,
        assignment_repo: AttendeeAssignmentRepository,
        team_repo: TeamRepository,
    ):
        self._event_repo = event_repo
        self._occurrence_repo = occurrence_repo
        self._catalog = catalog
        self._assignment_repo = assignment_repo
        self._team_repo = team_repo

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
        return Audience(
            occurrence=audience_occurrence,
            recipients=[
                RecipientContext(
                    attendee_id=attendee.id,
                    email=attendee.email.strip().lower(),
                    first_name=attendee.name,
                    last_name=attendee.surname,
                    is_staff=attendee.is_staff,
                    team=teams.get(attendee.team_id) if attendee.team_id is not None else None,
                    options=tuple(attendee.paid_options),
                    order_id=attendee.order_id,
                    occurrence=audience_occurrence,
                )
                for attendee in attendees
            ],
        )
