import bcrypt

from app.identity.domain.services.identity_provider import IdentityProvider, IdpUserInfo

DEV_PASSWORD = "quel-talent"


class MockIdentityProvider(IdentityProvider):
    """In-memory identity provider for local development and tests. Every account uses DEV_PASSWORD.

    The first account to log in becomes admin (JIT provisioning), so log in as admin@ first.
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
                IdpUserInfo(sub="mock|nouveau", email="nouveau@quel-talent.local"),
            ]
        }

    async def authenticate(self, email: str, password: str) -> IdpUserInfo | None:
        entry = self._users.get(email.strip().lower())
        if entry is None or not bcrypt.checkpw(password.encode(), entry[1]):
            return None
        return entry[0]
