import uuid
from abc import ABC, abstractmethod

from app.planning.domain.models.task import Task


class TaskRepository(ABC):
    @abstractmethod
    async def get_all_tasks(self, edition_id: int) -> list[Task]:
        """Tasks of an edition, done or not, in no particular order."""

    @abstractmethod
    async def get_tasks_of(self, user_id: uuid.UUID) -> list[Task]:
        """Tasks a member is in charge of, in every edition, in no particular order."""

    @abstractmethod
    async def find_task_by_id(self, task_id: int) -> Task | None:
        """Return a task by id."""

    @abstractmethod
    async def save_task(self, task: Task) -> Task:
        """Insert or update a task."""

    @abstractmethod
    async def delete_task(self, task_id: int) -> None:
        """Delete a task."""
