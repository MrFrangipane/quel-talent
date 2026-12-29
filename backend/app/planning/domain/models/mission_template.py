import datetime
from dataclasses import dataclass, field

from app.planning.domain.models.planning import Mission

# Any day will do to check a line.
_SOME_DAY = datetime.date(2000, 6, 1)


@dataclass
class MissionTemplateLine:
    """A mission, or a period to cut into shifts of `every_minutes`."""

    title: str
    department_id: int | None = None
    # Before the day of the event: 0 is that day, -1 the day after. None: no day.
    days_before: int | None = None
    start: datetime.time | None = None
    end: datetime.time | None = None
    every_minutes: int | None = None
    place: str = ""
    people_needed: int | None = None
    note: str = ""

    def check(self) -> None:
        """Same rules as for the missions it will become."""
        mission = self._as_mission()
        mission.check()
        if self.every_minutes is not None:
            mission.split(datetime.timedelta(minutes=self.every_minutes))

    def _as_mission(self) -> Mission:
        day = None if self.days_before is None else _SOME_DAY - datetime.timedelta(days=self.days_before)
        return Mission(occurrence_id=0, title=self.title, day=day, start=self.start, end=self.end)


@dataclass
class MissionTemplate:
    """A list of missions prepared for any edition. As for `TaskTemplate`, nothing links it to the
    missions once they are created. The lines stay in the order they were given."""

    name: str
    lines: list[MissionTemplateLine] = field(default_factory=list)
    id: int | None = None
