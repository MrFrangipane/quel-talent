from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.media.domain.models.media_file import MediaFile
from app.media.domain.repositories.media_repository import MediaRepository
from app.media.infrastructure.persistence.sqlalchemy_media_orm import MediaFileORM
from app.shared.persistence.organization_scope import every_organization


class SqlAlchemyMediaRepository(MediaRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_files(self, edition_id: int) -> list[MediaFile]:
        query = (
            select(MediaFileORM).where(MediaFileORM.edition_id == edition_id).order_by(MediaFileORM.id.desc())
        )
        return [self._to_domain(row) for row in (await self._session.execute(query)).scalars()]

    async def get_all_files(self) -> list[MediaFile]:
        return [self._to_domain(row) for row in (await self._session.execute(select(MediaFileORM))).scalars()]

    async def find_file_by_id(self, file_id: int) -> MediaFile | None:
        row = await self._session.get(MediaFileORM, file_id)
        return self._to_domain(row) if row else None

    async def find_file_by_token(self, token: str) -> MediaFile | None:
        query = select(MediaFileORM).where(MediaFileORM.token == token)
        with every_organization(self._session):
            row = (await self._session.execute(query)).scalar_one_or_none()
            return self._to_domain(row) if row else None

    async def add_file(self, file: MediaFile) -> MediaFile:
        orm = MediaFileORM(
            edition_id=file.edition_id,
            key=file.key,
            token=file.token,
            filename=file.filename,
            media_type=file.media_type,
            size_bytes=file.size_bytes,
            width=file.width,
            height=file.height,
            uploaded_by_email=file.uploaded_by_email,
        )
        self._session.add(orm)
        await self._session.flush()
        await self._session.refresh(orm)  # server-side uploaded_at
        return self._to_domain(orm)

    async def delete_file(self, file_id: int) -> None:
        await self._session.execute(delete(MediaFileORM).where(MediaFileORM.id == file_id))
        await self._session.flush()

    @staticmethod
    def _to_domain(orm: MediaFileORM) -> MediaFile:
        return MediaFile(
            id=orm.id,
            edition_id=orm.edition_id,
            key=orm.key,
            token=orm.token,
            filename=orm.filename,
            media_type=orm.media_type,
            size_bytes=orm.size_bytes,
            width=orm.width,
            height=orm.height,
            uploaded_by_email=orm.uploaded_by_email,
            uploaded_at=orm.uploaded_at,
        )
