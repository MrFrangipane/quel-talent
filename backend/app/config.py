import logging
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings

_logger = logging.getLogger(__name__)

DEV_SECRET_KEY = "dev-secret-key-change-me"
PLACEHOLDER_PREFIXES = ("change-me", "change_me")  # SECRET_KEY of the example files
BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Every setting has a default suitable for local development (SQLite, mock identity provider,
    demo HelloAsso data, emails logged to the console). On any other database than SQLite, the app
    refuses to start with a public SECRET_KEY or, unless `allow_mock_login`, the mock login."""

    # ── Core ──────────────────────────────────────────────
    app_name: str = "Quel Talent !"
    environment_label: str = ""  # e.g. "DEV": prefixed to outgoing email subjects
    database_url: str = "sqlite+aiosqlite:///./quel_talent.db"
    allowed_origins: list[str] = ["http://localhost:4200"]
    expose_docs: bool = True

    # ── Tokens ────────────────────────────────────────────
    secret_key: str = DEV_SECRET_KEY
    access_token_expire_minutes: int = 12 * 60

    # ── Identity provider (Auth0, Resource Owner Password grant). Empty → mock IdP ──
    auth0_domain: str = ""
    auth0_client_id: str = ""
    auth0_client_secret: str = ""
    auth0_audience: str = ""
    auth0_realm: str = ""  # database connection name, e.g. "Username-Password-Authentication"
    auth0_google_connection: str = "google-oauth2"  # social connection behind "Continuer avec Google"
    # When a user first logs in, copy the roles the legacy app assigned in Auth0 into the database
    # (see Auth0IdentityProvider). Auth0 itself is left untouched.
    auth0_migrate_roles: bool = True

    allow_mock_login: bool = False  # local Docker only: accept the public mock accounts on Postgres

    # ── HelloAsso. Empty → in-memory demo data ────────────
    helloasso_domain: str = "api.helloasso.com"
    helloasso_client_id: str = ""
    helloasso_client_secret: str = ""
    helloasso_organization: str = ""
    helloasso_cache_seconds: int = 600

    # ── Email (SMTP + STARTTLS). Empty host → emails are logged only ──
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_send_address: str = "noreply@quel-talent.local"
    organization_email_address: str = "tresorerie@quel-talent.local"
    home_url: str = "http://localhost:4200"
    logo_url: str = "http://localhost:4200/logo.png"

    # ── Mailing campaigns (Brevo). Empty key → emails are logged only ──
    brevo_host: str = "https://api.brevo.com/v3"
    brevo_api_key: str = ""
    mailing_from_email: str = "noreply@quel-talent.local"  # must be a sender verified in Brevo
    mailing_from_name: str = ""  # empty → app_name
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
        is_development = self.database_url.startswith("sqlite")
        if self._has_public_secret_key:
            if not is_development:
                raise ValueError(
                    "SECRET_KEY is empty or a public example: set a random one (openssl rand -hex 32)"
                )
            _logger.warning("SECRET_KEY is a public default: never use it in production")
        if not self.uses_auth0 and not is_development:
            if not self.allow_mock_login:
                raise ValueError(
                    "Auth0 is not configured, so anyone could log in with the public mock accounts: set "
                    "AUTH0_DOMAIN and AUTH0_CLIENT_ID (or ALLOW_MOCK_LOGIN=true, on your own machine only)"
                )
            _logger.warning("ALLOW_MOCK_LOGIN is on: anyone can log in with the public mock accounts")
        return self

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

    @property
    def uses_helloasso(self) -> bool:
        return bool(self.helloasso_client_id and self.helloasso_organization)

    @property
    def uses_smtp(self) -> bool:
        return bool(self.smtp_host)

    @property
    def uses_brevo(self) -> bool:
        return bool(self.brevo_api_key)


settings = Settings()
