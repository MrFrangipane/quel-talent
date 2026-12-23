import random
from collections import Counter

from app.ticketing.domain.models.attendee import AttendeeAssignment


class TeamAssignmentError(ValueError):
    pass


def assign_random_teams(
    assignments: list[AttendeeAssignment],
    team_ids: list[int],
    rng: random.Random | None = None,
    reshuffle: bool = False,
) -> None:
    """Spread attendees without a team over the teams, as evenly as the existing members allow. Staff
    and non-staff are balanced separately. Existing members keep their team, unless `reshuffle` is set:
    everyone is then assigned again. Mutates `assignments` in place."""
    if not team_ids:
        raise TeamAssignmentError("Aucune équipe à remplir")
    rng = rng or random.Random()
    if reshuffle:
        for assignment in assignments:
            assignment.team_id = None

    totals = Counter(a.team_id for a in assignments)
    for is_staff in (False, True):
        _assign_group([a for a in assignments if a.is_staff == is_staff], team_ids, totals, rng)


def _assign_group(
    group: list[AttendeeAssignment], team_ids: list[int], totals: Counter, rng: random.Random
) -> None:
    """Give each attendee the team with the fewest members of the group. Ties go to the smallest team
    overall, so that the staff's remainder does not land on the teams that already took the others'."""
    counts = Counter(a.team_id for a in group)
    unassigned = [a for a in group if a.team_id not in team_ids]
    rng.shuffle(unassigned)
    for attendee in unassigned:
        team_id = min(team_ids, key=lambda t: (counts[t], totals[t], rng.random()))
        attendee.team_id = team_id
        counts[team_id] += 1
        totals[team_id] += 1
