import uuid

from sqlalchemy import JSON, Boolean, ForeignKey, String, Uuid, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.association_scope import AssociationOwned
from app.shared.persistence.sqlalchemy_database import Base


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    idp_sub: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    surname: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    is_superuser: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())


class MembershipORM(AssociationOwned, Base):
    __tablename__ = "memberships"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), primary_key=True)
    association_id: Mapped[int] = mapped_column(
        ForeignKey("associations.id"), primary_key=True, autoincrement=False, index=True
    )
    roles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
