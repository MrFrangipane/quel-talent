import logging
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings

_logger = logging.getLogger(__name__)

DEV_SECRET_KEY = "dev-secret-key-change-me"
BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Every setting has a default suitable for local development (SQLite, mock identity provider,
    demo HelloAsso data, emails logged to the console)."""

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

    # ── Brevo (mailing campaigns CLI) ─────────────────────
    brevo_host: str = "https://api.brevo.com/v3"
    brevo_api_key: str = ""

    # ── Files ─────────────────────────────────────────────
    upload_path: str = "uploads"
    resources_path: str = str(BACKEND_ROOT / "resources")
    max_upload_size_bytes: int = 15 * 1024 * 1024

    model_config = {"env_file": ".env", "extra": "ignore"}

    @model_validator(mode="after")
    def _warn_on_dev_secret(self) -> "Settings":
        if self.secret_key == DEV_SECRET_KEY:
            _logger.warning("SECRET_KEY is the development default: never use it in production")
        return self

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


settings = Settings()
