import csv
import io
from dataclasses import dataclass

from app.surveys.application.dto.surveys_dto import AnswersTableResponse
from app.surveys.domain.repositories.survey_repository import SurveyRepository
from app.surveys.domain.services.survey_audience import SurveyAudience
from app.surveys.domain.services.visibility import format_answer

IDENTITY_COLUMNS = ["email", "name", "surname"]


@dataclass(frozen=True)
class CsvExport:
    filename: str
    content: str


def table_to_csv(table: AnswersTableResponse) -> str:
    """Excel-friendly CSV: UTF-8 BOM and `;` delimiter."""
    buffer = io.StringIO()
    buffer.write("﻿")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(table.columns)
    for row in table.rows:
        writer.writerow([row.get(column, "") for column in table.columns])
    return buffer.getvalue()


class GetSurveyAnswersQuery:
    """One row per respondent: identity, timestamps, then one column per question key."""

    def __init__(self, repo: SurveyRepository, audience: SurveyAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, slug: str) -> AnswersTableResponse | None:
        survey = await self._repo.find_survey_by_slug(slug, include_deleted=True)
        if survey is None:
            return None
        questions = survey.definition.questions
        holders = {h.id: h for h in await self._audience.list_holders(survey.occurrence_id)}
        rows = []
        for answer in await self._repo.find_all_answers(survey.id):
            holder = holders.get(answer.attendee_id)
            row = {
                "email": holder.email if holder else "",
                "name": holder.name if holder else "",
                "surname": holder.surname if holder else "",
                "created_at": answer.created_at.isoformat() if answer.created_at else "",
                "updated_at": answer.updated_at.isoformat() if answer.updated_at else "",
            }
            row.update({q.key: format_answer(answer.answers.get(q.key)) for q in questions})
            rows.append(row)
        columns = IDENTITY_COLUMNS + ["created_at", "updated_at"] + [q.key for q in questions]
        return AnswersTableResponse(columns=columns, rows=rows)

    async def execute_csv(self, slug: str) -> CsvExport | None:
        table = await self.execute(slug)
        return CsvExport(f"{slug}-reponses.csv", table_to_csv(table)) if table else None


class GetMissingAnswersQuery:
    """Ticket holders of the occurrence who have not answered yet."""

    def __init__(self, repo: SurveyRepository, audience: SurveyAudience):
        self._repo = repo
        self._audience = audience

    async def execute(self, slug: str) -> AnswersTableResponse | None:
        survey = await self._repo.find_survey_by_slug(slug, include_deleted=True)
        if survey is None:
            return None
        answered = {a.attendee_id for a in await self._repo.find_all_answers(survey.id)}
        holders = sorted(
            await self._audience.list_holders(survey.occurrence_id), key=lambda h: (h.name, h.surname)
        )
        return AnswersTableResponse(
            columns=IDENTITY_COLUMNS,
            rows=[
                {"email": h.email, "name": h.name, "surname": h.surname}
                for h in holders
                if h.id not in answered
            ],
        )

    async def execute_csv(self, slug: str) -> CsvExport | None:
        table = await self.execute(slug)
        return CsvExport(f"{slug}-reponses-manquantes.csv", table_to_csv(table)) if table else None
