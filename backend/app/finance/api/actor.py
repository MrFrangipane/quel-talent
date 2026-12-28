from pathlib import PurePath
from urllib.parse import quote

from fastapi import Response

from app.finance.domain.models.actor import Actor
from app.identity.domain.models.permission import Permission
from app.identity.domain.models.user import User


def actor_of(user: User) -> Actor:
    return Actor(user_id=user.id, is_manager=user.can(Permission.REVIEW_EXPENSES))


def image_media_type(content: bytes) -> str:
    return "image/png" if content.startswith(b"\x89PNG") else "image/jpeg"


IMAGE_RESPONSES = {200: {"content": {"image/jpeg": {}, "image/png": {}}}}


ORIGINAL_FILE_RESPONSES = {
    200: {
        "content": {"application/pdf": {}, "image/jpeg": {}, "image/png": {}, "application/octet-stream": {}}
    }
}

_ORIGINAL_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def original_file_response(filename: str, content: bytes) -> Response:
    """An uploaded proof as sent: shown in the browser when it can be (pdf, png, jpg), else downloaded."""
    media_type = _ORIGINAL_MEDIA_TYPES.get(PurePath(filename).suffix.lower())
    disposition = "inline" if media_type else "attachment"
    return Response(
        content=content,
        media_type=media_type or "application/octet-stream",
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(filename)}",
            "X-Content-Type-Options": "nosniff",
        },
    )
