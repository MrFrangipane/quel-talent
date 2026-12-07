import random

from app.ticketing.domain.models.attendee import AttendeeAssignment


class TeamAssignmentError(ValueError):
    pass


def assign_random_teams(
    assignments: list[AttendeeAssignment], team_ids: list[int], rng: random.Random | None = None
) -> None:
    """Spread unassigned attendees over the teams so that every team ends up with the same headcount
    (the last team takes the remainder). Staff and non-staff are balanced separately. Mutates
    `assignments` in place."""
    if not team_ids:
        raise TeamAssignmentError("Aucune équipe à remplir")
    rng = rng or random.Random()
    for is_staff in (False, True):
        group = [a for a in assignments if a.is_staff == is_staff]
        _assign_group(group, team_ids, rng)


def _assign_group(group: list[AttendeeAssignment], team_ids: list[int], rng: random.Random) -> None:
    unassigned = [a for a in group if a.team_id not in team_ids]
    if not group or not unassigned:
        return

    chunk, remainder = divmod(len(group), len(team_ids))
    targets = {
        team_id: chunk + (remainder if index == len(team_ids) - 1 else 0)
        for index, team_id in enumerate(team_ids)
    }
    left: dict[int, int] = {}
    for team_id in team_ids:
        left[team_id] = targets[team_id] - sum(1 for a in group if a.team_id == team_id)
        if left[team_id] < 0:
            raise TeamAssignmentError(
                "Une équipe est déjà trop remplie : des équipes ont-elles été ajoutées après l'assignation ?"
            )

    rng.shuffle(unassigned)
    index = 0
    for team_id, count in left.items():
        for attendee in unassigned[index : index + count]:
            attendee.team_id = team_id
        index += count
