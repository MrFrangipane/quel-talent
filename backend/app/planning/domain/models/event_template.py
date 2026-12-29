import datetime
from dataclasses import dataclass, field

from app.planning.domain.models.planning import Mission

# Any day will do to check a line.
_SOME_DAY = datetime.date(2000, 6, 1)


@dataclass
class TaskTemplateLine:
    title: str
    department_id: int | None = None
    # Before the day of the event: 0 is that day, -1 the day after. None: no due date.
    days_before: int | None = None
    note: str = ""


@dataclass
class MissionTemplateLine:
    """A mission, or a period to cut into shifts of `every_minutes`."""

    title: str
    department_id: int | None = None
    days_before: int | None = None  # as above. None: no day
    start: datetime.time | None = None
    end: datetime.time | None = None
    every_minutes: int | None = None
    place: str = ""
    people_needed: int | None = None
    note: str = ""

    def check(self) -> None:
        """Same rules as for the missions it will become."""
        day = None if self.days_before is None else _SOME_DAY
        mission = Mission(occurrence_id=0, title=self.title, day=day, start=self.start, end=self.end)
        mission.check()
        if self.every_minutes is not None:
            mission.split(datetime.timedelta(minutes=self.every_minutes))


@dataclass
class EventTemplate:
    """The tasks and missions prepared for any edition. Nothing links it to those once they are created:
    changing one never changes the other. The missions stay in the order they were given."""

    name: str
    tasks: list[TaskTemplateLine] = field(default_factory=list)
    missions: list[MissionTemplateLine] = field(default_factory=list)
    id: int | None = None

    def sort_tasks(self) -> None:
        """In the order they are due, like the tasks of an edition. Those without a due date last."""
        self.tasks.sort(key=lambda line: (line.days_before is None, -(line.days_before or 0)))
