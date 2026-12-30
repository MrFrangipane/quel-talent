import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.money_column import MONEY
from app.shared.persistence.organization_scope import OrganizationOwned
from app.shared.persistence.sqlalchemy_database import Base


class ExpenseTypeORM(OrganizationOwned, Base):
    __tablename__ = "expense_types"
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_expense_types_organization_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    icon: Mapped[str] = mapped_column(String(64), nullable=False, server_default="pi pi-tag")


class IncomeTypeORM(OrganizationOwned, Base):
    __tablename__ = "income_types"
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_income_types_organization_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    icon: Mapped[str] = mapped_column(String(64), nullable=False, server_default="pi pi-tag")


class ProofStateORM(OrganizationOwned, Base):
    __tablename__ = "proof_states"
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_proof_states_organization_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    icon: Mapped[str] = mapped_column(String(64), nullable=False, server_default="pi pi-circle")
    color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="secondary")
    allow_manual_assignation: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    require_comment: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    valid_for_budget: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    valid_for_report: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    mark_as_paid: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    editable_by_owner: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())


class ExpenseReportORM(OrganizationOwned, Base):
    __tablename__ = "expense_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False, index=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, server_default="0")
    pdf_filename: Mapped[str] = mapped_column(String(512), nullable=False, server_default="")


class ExpenseProofORM(OrganizationOwned, Base):
    __tablename__ = "expense_proofs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False, index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    expense_type_id: Mapped[int] = mapped_column(ForeignKey("expense_types.id"), nullable=False)
    state_id: Mapped[int] = mapped_column(ForeignKey("proof_states.id"), nullable=False)
    report_id: Mapped[int | None] = mapped_column(ForeignKey("expense_reports.id"), nullable=True)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", name="fk_expense_proofs_reviewed_by_user_id_users"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_internal: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    upload_folder: Mapped[str] = mapped_column(String(64), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class IncomeProofORM(OrganizationOwned, Base):
    __tablename__ = "income_proofs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False, index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    # NULL: general income of the edition, not part of any department's budget.
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    income_type_id: Mapped[int] = mapped_column(ForeignKey("income_types.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    upload_folder: Mapped[str] = mapped_column(String(64), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
