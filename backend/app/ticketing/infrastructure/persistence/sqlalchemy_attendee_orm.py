from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.organization_scope import OrganizationOwned
from app.shared.persistence.sqlalchemy_database import Base


class TeamORM(OrganizationOwned, Base):
    __tablename__ = "attendee_teams"
    __table_args__ = (UniqueConstraint("edition_id", "name", name="uq_attendee_teams_edition_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="#3b82f6")
    secondary_color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    background_color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    text_color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    banner_url: Mapped[str] = mapped_column(String(2000), nullable=False, server_default="")
    logo_url: Mapped[str] = mapped_column(String(2000), nullable=False, server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    field_values: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, server_default="{}")


class AttendeeAssignmentORM(OrganizationOwned, Base):
    __tablename__ = "attendees"
    __table_args__ = (UniqueConstraint("attendee_id", "edition_id", name="uq_attendees_attendee_edition"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attendee_id: Mapped[str] = mapped_column(String(64), nullable=False)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    is_staff: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    team_id: Mapped[int | None] = mapped_column(ForeignKey("attendee_teams.id"), nullable=True)


class InviteeORM(OrganizationOwned, Base):
    __tablename__ = "invitees"
    __table_args__ = (UniqueConstraint("edition_id", "email", name="uq_invitees_edition_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    last_name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    group: Mapped[str] = mapped_column("group_name", String(64), nullable=False, server_default="")
    linked_attendee_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    other_attendee_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, server_default="[]")
    added_by_email: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    added_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    waitlisted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    offered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    declined_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
