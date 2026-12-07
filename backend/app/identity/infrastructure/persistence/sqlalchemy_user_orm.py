import uuid

from sqlalchemy import JSON, Boolean, String, Uuid, true
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.sqlalchemy_database import Base


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    idp_sub: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    surname: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    roles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
