import uuid
from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt

from app.identity.domain.services.token_service import TokenService

_ALGORITHM = "HS256"


class JwtTokenService(TokenService):
    def __init__(self, secret_key: str, expire_minutes: int):
        self._secret_key = secret_key
        self._expire_minutes = expire_minutes

    def create_access_token(self, user_id: uuid.UUID, roles: list[str]) -> str:
        expire = datetime.now(UTC) + timedelta(minutes=self._expire_minutes)
        return jwt.encode(
            {"sub": str(user_id), "roles": roles, "exp": expire}, self._secret_key, algorithm=_ALGORITHM
        )

    def decode_token(self, token: str) -> uuid.UUID | None:
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[_ALGORITHM])
            if "purpose" in payload:  # signed for something else, e.g. a backup download link
                return None
            return uuid.UUID(payload["sub"])
        except (JWTError, KeyError, ValueError):
            return None
