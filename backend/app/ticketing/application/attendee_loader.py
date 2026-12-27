from collections import Counter

from app.shared.domain.services.ticketing_catalog import TicketingCatalog
from app.ticketing.domain.models.attendee import Attendee, AttendeeAssignment
from app.ticketing.domain.repositories.attendee_repository import AttendeeAssignmentRepository
from app.ticketing.domain.services.occurrence_directory import TicketedOccurrence


async def load_attendees(
    occurrence: TicketedOccurrence, catalog: TicketingCatalog, repo: AttendeeAssignmentRepository
) -> list[Attendee]:
    """Ticket holders of every platform event linked to the occurrence, merged with local assignments.
    Holders without stored assignment are neither staff nor in a team."""
    assignments = {a.attendee_id: a for a in await repo.get_all_assignments(occurrence.id)}
    attendees: dict[str, Attendee] = {}
    for slug in occurrence.helloasso_slugs:
        for holder in await catalog.list_ticket_holders(slug):
            if holder.id in attendees:
                continue
            assignment = assignments.get(holder.id) or AttendeeAssignment(holder.id, occurrence.id)
            attendees[holder.id] = Attendee(
                id=holder.id,
                email=holder.email,
                name=holder.name,
                surname=holder.surname,
                paid_options=list(holder.paid_options),
                is_staff=assignment.is_staff,
                team_id=assignment.team_id,
                order_id=holder.order_id,
            )
    return sorted(attendees.values(), key=lambda a: (a.name, a.surname))


async def count_team_members(
    occurrence: TicketedOccurrence, catalog: TicketingCatalog, repo: AttendeeAssignmentRepository
) -> Counter[int | None]:
    """Attendees per team id. Counts ticket holders, not stored assignments: those outlive a refund."""
    return Counter(a.team_id for a in await load_attendees(occurrence, catalog, repo))
