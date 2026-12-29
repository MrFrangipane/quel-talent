from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.sqlalchemy_database import Base


class MailTemplateORM(Base):
    __tablename__ = "mail_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    body_mjml: Mapped[str] = mapped_column(Text, nullable=False)
    preview_scope: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "team", "edition"
    updated_by_email: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )


class MailStyleORM(Base):
    """One row at most (id 1), none until an admin saves it."""

    __tablename__ = "mail_style"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    font: Mapped[str] = mapped_column(String(32), nullable=False)
    text_size: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str] = mapped_column(String(7), nullable=False)
    background_color: Mapped[str] = mapped_column(String(7), nullable=False)
    text_color: Mapped[str] = mapped_column(String(7), nullable=False)


class MailCampaignORM(Base):
    __tablename__ = "mail_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    occurrence_id: Mapped[int] = mapped_column(ForeignKey("event_occurrences.id"), nullable=False, index=True)
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("mail_templates.id", ondelete="SET NULL"), nullable=True
    )
    template_name: Mapped[str] = mapped_column(String(255), nullable=False)
    subject_source: Mapped[str] = mapped_column(String(500), nullable=False)
    body_source: Mapped[str] = mapped_column(Text, nullable=False)
    recipient_filter: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_by_email: Mapped[str] = mapped_column(String(255), nullable=False)
    client_request_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    # The first campaign of the passes sending one template to the same filter (its own id for a first pass).
    series_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)


class MailDeliveryORM(Base):
    __tablename__ = "mail_deliveries"
    __table_args__ = (UniqueConstraint("unsubscribe_token", name="uq_mail_deliveries_unsubscribe_token"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("mail_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # `invitee:<id>` or `attendee:<id>`: who received it, before and after they bought a ticket.
    contact_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    attendee_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    invitee_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # no foreign key: history
    unsubscribe_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(600), nullable=False)
    html: Mapped[str] = mapped_column(Text, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class MailSuppressionORM(Base):
    """Emails that receive no campaign, whatever the edition."""

    __tablename__ = "mail_suppressions"
    __table_args__ = (UniqueConstraint("email", name="uq_mail_suppressions_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
