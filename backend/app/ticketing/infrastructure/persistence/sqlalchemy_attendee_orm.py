from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.sqlalchemy_database import Base


class TeamORM(Base):
    __tablename__ = "attendee_teams"
    __table_args__ = (UniqueConstraint("occurrence_id", "name", name="uq_attendee_teams_occurrence_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    occurrence_id: Mapped[int] = mapped_column(ForeignKey("event_occurrences.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="#3b82f6")


class AttendeeAssignmentORM(Base):
    __tablename__ = "attendees"
    __table_args__ = (
        UniqueConstraint("attendee_id", "occurrence_id", name="uq_attendees_attendee_occurrence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attendee_id: Mapped[str] = mapped_column(String(64), nullable=False)
    occurrence_id: Mapped[int] = mapped_column(ForeignKey("event_occurrences.id"), nullable=False, index=True)
    is_staff: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    team_id: Mapped[int | None] = mapped_column(ForeignKey("attendee_teams.id"), nullable=True)
