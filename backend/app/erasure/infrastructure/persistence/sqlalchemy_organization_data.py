from sqlalchemy import Table, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.erasure.domain.models.organization_files import OrganizationFiles
from app.erasure.domain.services.ports import OrganizationData
from app.identity.domain.models.user import fictional_sub
from app.identity.infrastructure.persistence.sqlalchemy_user_orm import UserORM
from app.organizations.infrastructure.persistence.sqlalchemy_organization_orm import OrganizationORM
from app.shared.domain.errors import BusinessRuleViolation
from app.shared.persistence.organization_scope import (
    current_organization_id,
    enter_organization,
    every_organization,
    owned_tables,
)
from app.shared.persistence.sqlalchemy_database import Base

KEPT_BY_RESET = frozenset({"memberships", "service_accounts"})


class SqlAlchemyOrganizationData(OrganizationData):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def enter(self, organization_id: int) -> None:
        enter_organization(self._session, organization_id)
        await self._session.execute(
            select(OrganizationORM.id).where(OrganizationORM.id == organization_id).with_for_update()
        )

    async def list_files(self) -> OrganizationFiles:
        return await self._files(current_organization_id(self._session))

    async def _files(self, organization_id: int | None) -> OrganizationFiles:
        """None: of every organization."""

        async def values(*columns: str) -> set[str]:
            found: set[str] = set()
            for name in columns:
                table_name, column_name = name.split(".")
                table = Base.metadata.tables[table_name]
                query = select(table.c[column_name])
                if organization_id is not None:
                    owner = table.c.id if table_name == "organizations" else table.c.organization_id
                    query = query.where(owner == organization_id)
                found.update(value for value in await self._session.scalars(query) if value)
            return found

        # Whole tables, which the filter of the session does not cover: each query says whose rows.
        with every_organization(self._session):
            return OrganizationFiles(
                proof_folders=await values("expense_proofs.upload_folder", "income_proofs.upload_folder"),
                report_filenames=await values("expense_reports.pdf_filename"),
                media_tokens=await values("media_files.token"),
                moodboard_tokens=await values("moodboard_items.image_token"),
                logo_tokens=await values("organizations.logo_token"),
            )

    # Both check the organization here too, in the database: nothing else in the app erases one.
    async def empty_sandbox(self) -> None:
        if not (await self._state()).is_sandbox:
            raise BusinessRuleViolation("Cette organisation n'est pas un bac à sable")
        await self._erase(KEPT_BY_RESET)

    async def delete_organization(self) -> None:
        state = await self._state()
        if state.is_active and not state.is_sandbox:
            raise BusinessRuleViolation("Désactivez d'abord cette organisation")
        organization_id = current_organization_id(self._session)
        await self._erase(frozenset())
        await self._session.execute(
            delete(UserORM).where(UserORM.idp_sub.startswith(fictional_sub(organization_id), autoescape=True))
        )
        await self._session.execute(delete(OrganizationORM).where(OrganizationORM.id == organization_id))
        self._session.expunge_all()

    async def _state(self):
        query = select(
            OrganizationORM.is_active, OrganizationORM.sandbox_filled_on.is_not(None).label("is_sandbox")
        )
        return (
            await self._session.execute(
                query.where(OrganizationORM.id == current_organization_id(self._session))
            )
        ).one()

    async def _erase(self, kept: frozenset[str]) -> None:
        organization_id = current_organization_id(self._session)
        with every_organization(self._session):
            for table in self._owned_tables():
                if table.name not in kept:
                    await self._session.execute(
                        delete(table).where(table.c.organization_id == organization_id)
                    )
        self._session.expunge_all()  # what was read of them no longer exists

    @staticmethod
    def _owned_tables() -> list[Table]:
        """Children first. All of them: the data of a new feature is erased without a change here."""
        owned = owned_tables(dict(Base.metadata.tables))
        return [table for table in reversed(Base.metadata.sorted_tables) if table in owned]

    async def without_used(self, files: OrganizationFiles) -> OrganizationFiles:
        return files.without(await self._files(None))
