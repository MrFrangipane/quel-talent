from urllib.parse import urlencode

import bcrypt

from app.identity.domain.services.identity_provider import IdentityProvider, IdpRole, IdpUserInfo

DEV_PASSWORD = "quel-talent"
MOCK_GOOGLE_CONSENT_PATH = "/api/v1/auth/google/mock-consent"
MOCK_GOOGLE_CODE_PREFIX = "mock-google:"

# Accounts offered on the mock Google consent page. Any other email can be typed in there too.
MOCK_GOOGLE_ACCOUNTS = [
    IdpUserInfo(sub="google-oauth2|mock-gaby", email="gaby@gmail.test", name="Gaby", surname="Google"),
    IdpUserInfo(sub="google-oauth2|mock-sam", email="sam@gmail.test", name="Sam", surname="Sans-Rôle"),
]


class MockIdentityProvider(IdentityProvider):
    """In-memory identity provider for local development and tests. Every account uses DEV_PASSWORD.

    The first account to log in becomes admin (JIT provisioning), so log in as admin@ first.

    "Continuer avec Google" redirects to a mock consent page served by the API, which sends the
    browser back to the frontend callback with a fake authorization code, like Auth0 would.
    """

    def __init__(self) -> None:
        password_hash = bcrypt.hashpw(DEV_PASSWORD.encode(), bcrypt.gensalt(rounds=4))
        self._users: dict[str, tuple[IdpUserInfo, bytes]] = {
            info.email: (info, password_hash)
            for info in [
                IdpUserInfo(sub="mock|admin", email="admin@quel-talent.local", name="Ada", surname="Admin"),
                IdpUserInfo(
                    sub="mock|tresorier",
                    email="tresorier@quel-talent.local",
                    name="Théo",
                    surname="Trésorier",
                ),
                IdpUserInfo(
                    sub="mock|membre", email="membre@quel-talent.local", name="Mona", surname="Membre"
                ),
                IdpUserInfo(
                    sub="mock|organisateur",
                    email="organisateur@quel-talent.local",
                    name="Omar",
                    surname="Organisateur",
                ),
                IdpUserInfo(
                    sub="mock|communication",
                    email="communication@quel-talent.local",
                    name="Cleo",
                    surname="Communication",
                ),
                IdpUserInfo(sub="mock|nouveau", email="nouveau@quel-talent.local"),
            ]
        }
        self._google_users = {info.email: info for info in MOCK_GOOGLE_ACCOUNTS}
        # Roles "assigned in Auth0" by sub, to exercise the legacy role migration. Empty by default.
        self.legacy_roles: dict[str, list[IdpRole]] = {}

    async def authenticate(self, email: str, password: str) -> IdpUserInfo | None:
        entry = self._users.get(email.strip().lower())
        if entry is None or not bcrypt.checkpw(password.encode(), entry[1]):
            return None
        return entry[0]

    def google_authorize_url(self, redirect_uri: str, state: str) -> str:
        return f"{MOCK_GOOGLE_CONSENT_PATH}?{urlencode({'redirect_uri': redirect_uri, 'state': state})}"

    async def exchange_code(self, code: str, redirect_uri: str) -> IdpUserInfo | None:
        if not code.startswith(MOCK_GOOGLE_CODE_PREFIX):
            return None
        email = code.removeprefix(MOCK_GOOGLE_CODE_PREFIX).strip().lower()
        if "@" not in email:
            return None
        return self._google_users.get(email) or IdpUserInfo(sub=f"google-oauth2|mock-{email}", email=email)

    async def get_user_profile(self, sub: str) -> IdpUserInfo | None:
        accounts = [info for info, _ in self._users.values()] + list(self._google_users.values())
        return next((info for info in accounts if info.sub == sub), None)

    async def get_legacy_roles(self, sub: str) -> list[IdpRole]:
        return list(self.legacy_roles.get(sub, []))
