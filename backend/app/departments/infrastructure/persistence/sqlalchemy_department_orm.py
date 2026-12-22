import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.money_column import MONEY
from app.shared.persistence.sqlalchemy_database import Base


class DepartmentORM(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    icon: Mapped[str] = mapped_column(String(64), nullable=False, server_default="pi pi-users")


class DepartmentBudgetORM(Base):
    __tablename__ = "department_budgets"
    __table_args__ = (
        UniqueConstraint(
            "occurrence_id", "department_id", name="uq_department_budgets_occurrence_department"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), nullable=False)
    occurrence_id: Mapped[int] = mapped_column(ForeignKey("event_occurrences.id"), nullable=False, index=True)
    allocated_budget: Mapped[Decimal] = mapped_column(MONEY, nullable=False, server_default="0")
    chief_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    deputy_chief_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id"), nullable=True
    )
    deputy_chief_2_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id"), nullable=True
    )
