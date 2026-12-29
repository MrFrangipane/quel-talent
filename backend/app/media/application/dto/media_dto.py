import datetime

from pydantic import BaseModel

from app.media.domain.models.media_file import MediaFile
from app.media.domain.services.media_links import MediaLinks


class MediaFileResponse(BaseModel):
    id: int
    occurrence_id: int
    key: str
    filename: str
    url: str
    media_type: str
    is_image: bool
    size_bytes: int
    width: int | None
    height: int | None
    uploaded_by_email: str
    uploaded_at: datetime.datetime


def to_media_response(file: MediaFile, links: MediaLinks) -> MediaFileResponse:
    return MediaFileResponse(
        id=file.id,
        occurrence_id=file.occurrence_id,
        key=file.key,
        filename=file.filename,
        url=links.url(file),
        media_type=file.media_type,
        is_image=file.is_image,
        size_bytes=file.size_bytes,
        width=file.width,
        height=file.height,
        uploaded_by_email=file.uploaded_by_email,
        uploaded_at=file.uploaded_at,
    )
