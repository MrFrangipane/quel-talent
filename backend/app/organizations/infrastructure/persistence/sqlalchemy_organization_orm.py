from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.organization_scope import OrganizationOwned
from app.shared.persistence.sqlalchemy_database import Base


class OrganizationORM(Base):
    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_organizations_slug"),
        UniqueConstraint("join_secret", name="uq_organizations_join_secret"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(60), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    join_secret: Mapped[str] = mapped_column(String(64), nullable=False)
    color: Mapped[str] = mapped_column(String(7), nullable=False, server_default="")
    logo_token: Mapped[str] = mapped_column(String(64), nullable=False, server_default="")
    sandbox_filled_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # None: not a sandbox


class ServiceAccountsORM(OrganizationOwned, Base):
    """One row at most per organization, none until an admin saves it."""

    __tablename__ = "service_accounts"

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"), primary_key=True, autoincrement=False
    )
    treasurer_email: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    helloasso_organization: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    helloasso_client_id: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    helloasso_client_secret_encrypted: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    brevo_api_key_encrypted: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    mail_from_email: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    mail_from_name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
