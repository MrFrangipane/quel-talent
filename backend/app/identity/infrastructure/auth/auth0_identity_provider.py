import logging

import httpx
from jose import jwt

from app.identity.domain.services.identity_provider import IdentityProvider, IdpUserInfo

_logger = logging.getLogger(__name__)


class Auth0IdentityProvider(IdentityProvider):
    """Verifies credentials against Auth0 with the Resource Owner Password grant (password-realm).

    The Auth0 application must allow the "Password" grant type. Accounts keep living in Auth0, so
    existing members log in with their usual email and password; roles are managed locally.
    """

    def __init__(self, domain: str, client_id: str, client_secret: str, audience: str, realm: str):
        self._token_url = f"https://{domain}/oauth/token"
        self._client_id = client_id
        self._client_secret = client_secret
        self._audience = audience
        self._realm = realm

    async def authenticate(self, email: str, password: str) -> IdpUserInfo | None:
        body = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "username": email,
            "password": password,
            "scope": "openid profile email",
        }
        if self._realm:
            body.update(grant_type="http://auth0.com/oauth/grant-type/password-realm", realm=self._realm)
        else:
            body["grant_type"] = "password"
        if self._audience:
            body["audience"] = self._audience

        async with httpx.AsyncClient(timeout=15) as http:
            response = await http.post(self._token_url, json=body)
        if response.status_code in (401, 403):
            return None
        if response.status_code >= 400:
            _logger.error("Auth0 authentication failed: %s %s", response.status_code, response.text)
            return None

        # The id_token was just received over TLS from Auth0 itself: its claims can be read directly.
        claims = jwt.get_unverified_claims(response.json()["id_token"])
        return IdpUserInfo(
            sub=claims["sub"],
            email=claims.get("email", email).lower(),
            name=claims.get("given_name", ""),
            surname=claims.get("family_name", ""),
        )
