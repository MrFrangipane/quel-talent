import logging
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings

_logger = logging.getLogger(__name__)

DEV_SECRET_KEY = "dev-secret-key-change-me"
DEV_ENCRYPTION_KEY = "dev-encryption-key-change-me"
PLACEHOLDER_PREFIXES = ("change-me", "change_me")  # SECRET_KEY of the example files
BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Every setting has a default suitable for local development (SQLite, mock identity provider,
    demo HelloAsso data for the organizations without an account, emails logged to the console). On any other
    database than SQLite, the app refuses to start with a public SECRET_KEY or, unless `allow_mock_login`,
    the mock login."""

    # ── Core ──────────────────────────────────────────────
    app_name: str = "Quel Talent !"
    environment_label: str = ""  # e.g. "DEV": prefixed to outgoing email subjects
    database_url: str = "sqlite+aiosqlite:///./quel_talent.db"
    allowed_origins: list[str] = ["http://localhost:4200"]
    expose_docs: bool = True

    # ── Tokens ────────────────────────────────────────────
    secret_key: str = DEV_SECRET_KEY
    access_token_expire_minutes: int = 12 * 60

    # Encrypts the accounts each organization saves (HelloAsso, Brevo). Backups hold them encrypted, without
    # this key: keep a copy elsewhere. If it is lost or changed, they must be entered again.
    encryption_key: str = DEV_ENCRYPTION_KEY

    # ── Identity provider (Auth0, Resource Owner Password grant). Empty → mock IdP ──
    auth0_domain: str = ""
    auth0_client_id: str = ""
    auth0_client_secret: str = ""
    auth0_audience: str = ""
    auth0_realm: str = ""  # database connection name, e.g. "Username-Password-Authentication"
    auth0_google_connection: str = "google-oauth2"  # social connection behind "Continuer avec Google"
    # When a legacy backup is imported, give its users the roles the legacy app assigned them in Auth0
    # (see Auth0IdentityProvider). Auth0 itself is left untouched.
    auth0_migrate_roles: bool = True

    allow_mock_login: bool = False  # local Docker only: accept the public mock accounts on Postgres

    # ── HelloAsso (each organization enters its own account in the app) ──
    helloasso_domain: str = "api.helloasso.com"
    helloasso_cache_seconds: int = 600

    # ── Email (SMTP + STARTTLS). Empty host → emails are logged only ──
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_send_address: str = "noreply@quel-talent.local"
    home_url: str = "http://localhost:4200"
    logo_url: str = "http://localhost:4200/logo.png"  # of the organizations that did not choose one

    # ── Mailing campaigns (Brevo; each organization enters its own account in the app) ──
    brevo_host: str = "https://api.brevo.com/v3"
    mailing_send_interval_seconds: float = 0.2  # pause between two emails, to stay under Brevo's rate limit
    mailing_max_attempts: int = 3
    mailing_worker_enabled: bool = True  # sends the queued emails in the background

    # ── Files ─────────────────────────────────────────────
    upload_path: str = "uploads"
    resources_path: str = str(BACKEND_ROOT / "resources")
    max_upload_size_bytes: int = 15 * 1024 * 1024

    # Input hidden: a settings error must not print the secrets in the logs.
    model_config = {"env_file": ".env", "extra": "ignore", "hide_input_in_errors": True}

    @model_validator(mode="after")
    def _refuse_unsafe_defaults(self) -> "Settings":
        if self._has_public_secret_key:
            if not self.is_development:
                raise ValueError(
                    "SECRET_KEY is empty or a public example: set a random one (openssl rand -hex 32)"
                )
            _logger.warning("SECRET_KEY is a public default: never use it in production")
        if not self.uses_auth0 and not self.is_development:
            if not self.allow_mock_login:
                raise ValueError(
                    "Auth0 is not configured, so anyone could log in with the public mock accounts: set "
                    "AUTH0_DOMAIN and AUTH0_CLIENT_ID (or ALLOW_MOCK_LOGIN=true, on your own machine only)"
                )
            _logger.warning("ALLOW_MOCK_LOGIN is on: anyone can log in with the public mock accounts")
        if not self.usable_encryption_key:
            _logger.warning("ENCRYPTION_KEY is empty or a public example: organizations cannot save accounts")
        return self

    @property
    def usable_encryption_key(self) -> str:
        """Empty when anyone could guess it, except in development."""
        key = self.encryption_key.strip()
        is_public = key == DEV_ENCRYPTION_KEY or key.lower().startswith(PLACEHOLDER_PREFIXES)
        return "" if is_public and not self.is_development else key

    @property
    def is_development(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def uses_demo_ticketing(self) -> bool:
        """Fake HelloAsso events for the organizations without an account: never on a real server."""
        return self.is_development or (self.allow_mock_login and not self.uses_auth0)

    @property
    def _has_public_secret_key(self) -> bool:
        key = self.secret_key.strip().lower()
        return not key or key == DEV_SECRET_KEY or key.startswith(PLACEHOLDER_PREFIXES)

    @property
    def uses_auth0(self) -> bool:
        return bool(self.auth0_domain and self.auth0_client_id)

    @property
    def login_callback_url(self) -> str:
        """Frontend page the identity provider redirects to after Google sign-in."""
        return f"{self.home_url.rstrip('/')}/login/callback"

    def organization_url(self, slug: str) -> str:
        """The pages of an organization."""
        return f"{self.home_url.rstrip('/')}/a/{slug}"

    @property
    def uses_smtp(self) -> bool:
        return bool(self.smtp_host)


settings = Settings()
