from abc import ABC, abstractmethod

from app.departments.domain.models.department import Department, DepartmentBudget


class DepartmentRepository(ABC):
    @abstractmethod
    async def get_all_departments(self) -> list[Department]:
        """Every department, ordered by name."""

    @abstractmethod
    async def find_department_by_id(self, department_id: int) -> Department | None:
        """Return a department by id."""

    @abstractmethod
    async def find_department_by_name(self, name: str) -> Department | None:
        """Return a department by its unique name."""

    @abstractmethod
    async def save_department(self, department: Department) -> Department:
        """Insert or update a department."""


class DepartmentBudgetRepository(ABC):
    @abstractmethod
    async def get_all_budgets(self, occurrence_id: int) -> list[DepartmentBudget]:
        """Stored budgets of an occurrence."""

    @abstractmethod
    async def find_budget(self, occurrence_id: int, department_id: int) -> DepartmentBudget | None:
        """Return the stored budget of a department for an occurrence."""

    @abstractmethod
    async def save_budget(self, budget: DepartmentBudget) -> DepartmentBudget:
        """Upsert on the natural key (occurrence, department)."""
