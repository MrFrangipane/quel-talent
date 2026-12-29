from abc import ABC, abstractmethod

from app.planning.domain.models.task_template import TaskTemplate


class TaskTemplateRepository(ABC):
    @abstractmethod
    async def get_all_templates(self) -> list[TaskTemplate]:
        """Every template with its lines, by name."""

    @abstractmethod
    async def find_template_by_id(self, template_id: int) -> TaskTemplate | None:
        """Return a template by id."""

    @abstractmethod
    async def save_template(self, template: TaskTemplate) -> TaskTemplate:
        """Insert or update a template. Its lines replace those it had."""

    @abstractmethod
    async def delete_template(self, template_id: int) -> None:
        """Delete a template and its lines."""
