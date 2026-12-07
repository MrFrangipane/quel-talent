from dataclasses import dataclass
from datetime import date


class InvalidReportQuery(ValueError):
    pass


@dataclass(frozen=True)
class PeriodQuery:
    start_date: date
    end_date: date

    def __post_init__(self) -> None:
        if self.end_date < self.start_date:
            raise InvalidReportQuery("end_date must be on or after start_date")
