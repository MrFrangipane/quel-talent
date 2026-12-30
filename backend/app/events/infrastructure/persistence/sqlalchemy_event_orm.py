from datetime import date
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.money_column import MONEY
from app.shared.persistence.organization_scope import OrganizationOwned
from app.shared.persistence.sqlalchemy_database import Base


class EventORM(OrganizationOwned, Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_events_organization_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    emoji: Mapped[str] = mapped_column(String(16), nullable=False)


class EditionORM(OrganizationOwned, Base):
    __tablename__ = "event_editions"
    __table_args__ = (UniqueConstraint("event_id", "name", name="uq_event_editions_event_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    helloasso_slugs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    attendance_limit: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    ticket_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False, server_default="0")
    budget_security_margin_percent: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
