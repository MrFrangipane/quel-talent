from abc import ABC, abstractmethod

from app.planning.domain.models.task import Task


class TaskRepository(ABC):
    @abstractmethod
    async def get_all_tasks(self, occurrence_id: int) -> list[Task]:
        """Tasks of an occurrence, done or not, in no particular order."""

    @abstractmethod
    async def get_tasks_of(self, volunteer_id: int) -> list[Task]:
        """Tasks a volunteer is in charge of, in every occurrence, in no particular order."""

    @abstractmethod
    async def find_task_by_id(self, task_id: int) -> Task | None:
        """Return a task by id."""

    @abstractmethod
    async def save_task(self, task: Task) -> Task:
        """Insert or update a task."""

    @abstractmethod
    async def delete_task(self, task_id: int) -> None:
        """Delete a task."""
