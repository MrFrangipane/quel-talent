from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.association_scope import AssociationOwned
from app.shared.persistence.sqlalchemy_database import Base


class AssociationORM(Base):
    __tablename__ = "associations"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_associations_slug"),
        UniqueConstraint("join_secret", name="uq_associations_join_secret"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(60), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    join_secret: Mapped[str] = mapped_column(String(64), nullable=False)
    color: Mapped[str] = mapped_column(String(7), nullable=False, server_default="")
    logo_token: Mapped[str] = mapped_column(String(64), nullable=False, server_default="")


class ServiceAccountsORM(AssociationOwned, Base):
    """One row at most per association, none until an admin saves it."""

    __tablename__ = "service_accounts"

    association_id: Mapped[int] = mapped_column(
        ForeignKey("associations.id"), primary_key=True, autoincrement=False
    )
    treasurer_email: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    helloasso_organization: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    helloasso_client_id: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    helloasso_client_secret_encrypted: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    brevo_api_key_encrypted: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    mail_from_email: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    mail_from_name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
