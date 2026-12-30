from sqlalchemy import JSON, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.organization_scope import OrganizationOwned
from app.shared.persistence.sqlalchemy_database import Base


class EditionContentORM(OrganizationOwned, Base):
    __tablename__ = "edition_contents"

    edition_id: Mapped[int] = mapped_column(
        ForeignKey("event_editions.id"), primary_key=True, autoincrement=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    secondary_color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    background_color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    text_color: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    banner_url: Mapped[str] = mapped_column(String(2000), nullable=False, server_default="")
    logo_url: Mapped[str] = mapped_column(String(2000), nullable=False, server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    field_values: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, server_default="{}")


class ContentFieldORM(OrganizationOwned, Base):
    __tablename__ = "content_fields"
    __table_args__ = (
        UniqueConstraint("edition_id", "scope", "key", name="uq_content_fields_edition_scope_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("event_editions.id"), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
