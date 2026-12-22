import pytest
from pydantic import ValidationError

from app.config import DEV_SECRET_KEY, Settings

POSTGRES = "postgresql+asyncpg://user:db-password@db/app"
AUTH0 = {"auth0_domain": "tenant.auth0.com", "auth0_client_id": "client"}


def _settings(**values) -> Settings:
    defaults = {"database_url": POSTGRES, "secret_key": "a-real-secret", "allow_mock_login": False}
    no_auth0 = {"auth0_domain": "", "auth0_client_id": ""}
    return Settings(_env_file=None, **{**defaults, **no_auth0, **values})


@pytest.mark.parametrize("key", ["", DEV_SECRET_KEY, "change-me-to-a-long-random-string", "CHANGE_ME"])
def test_public_secret_key_is_refused_on_postgres(key):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        _settings(secret_key=key, **AUTH0)


def test_mock_login_is_refused_on_postgres_unless_allowed():
    with pytest.raises(ValidationError, match="ALLOW_MOCK_LOGIN") as error:
        _settings()
    assert "db-password" not in str(error.value) and "a-real-secret" not in str(error.value)
    _settings(allow_mock_login=True)


def test_production_and_development_settings_are_accepted():
    _settings(**AUTH0)
    _settings(database_url="sqlite+aiosqlite:///./dev.db", secret_key=DEV_SECRET_KEY)
