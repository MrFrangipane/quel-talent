import logging
import time
from urllib.parse import quote, urlencode

import httpx
from jose import jwt

from app.identity.domain.services.identity_provider import IdentityProvider, IdpRole, IdpUserInfo

_logger = logging.getLogger(__name__)


class Auth0IdentityProvider(IdentityProvider):
    """Verifies credentials against Auth0.

    - Email/password: Resource Owner Password grant (password-realm). The Auth0 application must
      allow the "Password" grant type.
    - Google: authorization code flow through Auth0's social connection (`google_connection`). The
      application must allow the "Authorization Code" grant, have that connection enabled, and list
      `{HOME_URL}/login/callback` in its Allowed Callback URLs.

    Accounts keep living in Auth0, so existing members log in as usual; roles are managed locally.

    Legacy roles: the previous app assigned roles in Auth0. With `migrate_roles`, they are read
    through the Management API when a user first logs in, and copied to the database; Auth0 is left
    untouched so the legacy app keeps working. The same application must then be authorized for
    the Auth0 Management API (client credentials) with the `read:users` and `read:roles` scopes.
    """

    def __init__(
        self,
        domain: str,
        client_id: str,
        client_secret: str,
        audience: str,
        realm: str,
        google_connection: str = "google-oauth2",
        migrate_roles: bool = False,
    ):
        self._base_url = f"https://{domain}"
        self._token_url = f"{self._base_url}/oauth/token"
        self._client_id = client_id
        self._client_secret = client_secret
        self._audience = audience
        self._realm = realm
        self._google_connection = google_connection
        self._migrate_roles = migrate_roles
        self._management_url = f"{self._base_url}/api/v2"
        self._management_token = ""
        self._management_token_expires_at = 0.0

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
        return await self._request_token(body, fallback_email=email)

    def google_authorize_url(self, redirect_uri: str, state: str) -> str:
        params = {
            "response_type": "code",
            "client_id": self._client_id,
            "redirect_uri": redirect_uri,
            "scope": "openid profile email",
            "connection": self._google_connection,
            "state": state,
        }
        return f"{self._base_url}/authorize?{urlencode(params)}"

    async def exchange_code(self, code: str, redirect_uri: str) -> IdpUserInfo | None:
        body = {
            "grant_type": "authorization_code",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
        }
        return await self._request_token(body)

    async def _request_token(self, body: dict, fallback_email: str = "") -> IdpUserInfo | None:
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
            email=claims.get("email", fallback_email).lower(),
            name=claims.get("given_name", ""),
            surname=claims.get("family_name", ""),
        )

    # ── Legacy roles (Management API) ─────────────────────

    async def get_legacy_roles(self, sub: str) -> list[IdpRole]:
        if not self._migrate_roles:
            return []
        try:
            async with httpx.AsyncClient(timeout=15) as http:
                response = await http.get(
                    self._user_roles_url(sub), headers=await self._management_headers(http)
                )
                response.raise_for_status()
        except httpx.HTTPError as error:
            _logger.error("Could not read the Auth0 roles of %s: %s", sub, _describe(error))
            return []
        return [IdpRole(id=role["id"], name=role["name"]) for role in response.json()]

    def _user_roles_url(self, sub: str) -> str:
        return f"{self._management_url}/users/{quote(sub, safe='')}/roles"

    async def _management_headers(self, http: httpx.AsyncClient) -> dict[str, str]:
        if time.monotonic() >= self._management_token_expires_at:
            response = await http.post(
                self._token_url,
                json={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "audience": f"{self._management_url}/",
                },
            )
            response.raise_for_status()
            payload = response.json()
            self._management_token = payload["access_token"]
            # Renew a minute early so a token never expires mid-request.
            self._management_token_expires_at = time.monotonic() + payload.get("expires_in", 3600) - 60
        return {"Authorization": f"Bearer {self._management_token}"}


def _describe(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"{error.response.status_code} {error.response.text}"
    return repr(error)
