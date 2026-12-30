from abc import ABC, abstractmethod

from app.surveys.domain.models.survey import Survey, SurveyAnswer


class SurveyRepository(ABC):
    @abstractmethod
    async def find_all_surveys(self, edition_id: int, include_deleted: bool) -> list[Survey]:
        """Surveys of an edition, ordered by title."""

    @abstractmethod
    async def find_survey_by_slug(self, slug: str, include_deleted: bool = False) -> Survey | None:
        """Return a survey of the organization by its slug."""

    @abstractmethod
    async def is_slug_taken(self, slug: str) -> bool:
        """Whether any organization has a survey, even deleted, at this address."""

    @abstractmethod
    async def open_public_survey(self, slug: str) -> Survey | None:
        """The survey of a public link, whatever its organization: the rest of the request then works for that
        one. None when it is deleted, or when its organization is inactive."""

    @abstractmethod
    async def save_survey(self, survey: Survey) -> Survey:
        """Insert or update."""

    @abstractmethod
    async def count_answers(self, survey_id: int) -> int:
        """Number of respondents."""

    @abstractmethod
    async def find_all_answers(self, survey_id: int) -> list[SurveyAnswer]:
        """Every response to a survey, oldest first."""

    @abstractmethod
    async def find_answer(self, survey_id: int, attendee_id: str) -> SurveyAnswer | None:
        """The response of one attendee."""

    @abstractmethod
    async def save_answer(self, answer: SurveyAnswer) -> SurveyAnswer:
        """Upsert on (survey_id, attendee_id)."""
