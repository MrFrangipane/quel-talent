from dataclasses import dataclass, field


@dataclass
class TaskTemplateLine:
    title: str
    department_id: int | None = None
    # Before the day of the event: 0 is that day, -1 the day after. None: no due date.
    days_before: int | None = None
    note: str = ""


@dataclass
class TaskTemplate:
    """A list of tasks prepared for any edition. Nothing links it to the tasks once they are created: changing
    one never changes the other."""

    name: str
    lines: list[TaskTemplateLine] = field(default_factory=list)
    id: int | None = None

    def sort_lines(self) -> None:
        """In the order they are due, like the tasks of an edition. Those without a due date last."""
        self.lines.sort(key=lambda line: (line.days_before is None, -(line.days_before or 0)))
