import uuid
from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt

from app.maintenance.domain.services.ports import DownloadLinkSigner

_ALGORITHM = "HS256"
_PURPOSE = "backup-download"


class JwtDownloadLinkSigner(DownloadLinkSigner):
    """A JWT with its own purpose claim, so an access token cannot be used as a link and back."""

    def __init__(self, secret_key: str, lifetime: timedelta):
        self._secret_key = secret_key
        self._lifetime = lifetime

    def sign(self, user_id: uuid.UUID) -> tuple[str, datetime]:
        expires_at = datetime.now(UTC) + self._lifetime
        token = jwt.encode(
            {"sub": str(user_id), "purpose": _PURPOSE, "exp": expires_at},
            self._secret_key,
            algorithm=_ALGORITHM,
        )
        return token, expires_at

    def verify(self, token: str) -> uuid.UUID | None:
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[_ALGORITHM])
            if payload.get("purpose") != _PURPOSE:
                return None
            return uuid.UUID(payload["sub"])
        except (JWTError, KeyError, ValueError):
            return None
